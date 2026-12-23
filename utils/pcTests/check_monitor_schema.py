#!/usr/bin/env python3
"""Check the database schema of the Non-Intrusive DDS Recorder.

The recorder has no C++ test suite, so this script is the regression check for both halves of
the schema.  The *DDS Record & Replay* tables are always written; -queryable adds to them,
rather than replacing them as it once did, so a recording made with it is still replayable.
The script records the fixture captures both ways and asserts the shape and the content.

Every data type now comes from the file given with -idl, so each capture is recorded with the
IDL file that sits beside it.  Without one the recording still happens, it just carries no type
description and gets no per-topic table.

The expected numbers were obtained by decoding the captures independently of the recorder:
HelloWorld.pcap carries 31 user DATA submessages of which 30 have a distinct
(writer_guid, sequence_number), and complextype_in_sequence.pcap carries 13 with no
duplicates.

The recorder returns the same non-zero exit status on success and on failure, so the exit
status is never consulted; stdout and the resulting database are.

Standard library only.  The dev container has no sqlite3 CLI.
"""

import argparse
import base64
import datetime
import hashlib
import os
import re
import shutil
import sqlite3
import struct
import subprocess
import sys
import tempfile

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
CAPTURES = os.path.join(REPO, 'utils', 'pcTests', 'capturefiles')
HELLOWORLD = os.path.join(REPO, 'examples', 'HelloWorld', 'HelloWorld.pcap')
HELLOWORLD_IDL = os.path.join(REPO, 'examples', 'HelloWorld', 'HelloWorld.idl')

# Written whatever the arguments.
MONITOR_TABLES = {
    'Types', 'Topics', 'Messages',
    'Partitions', 'TopicsPartitions', 'MessagesPartitions',
}

# Added by -queryable, beside the per-topic data tables.
QUERYABLE_TABLES = {'Endpoints', 'DiscoveryMessages', 'MessagesCapture', 'DataTables'}

# Dropped with the TypeCode support they belonged to.
REMOVED_TABLES = {'_topics', '_endpoints', '_endpointDiscoveryMessages'}

GUID_RE = re.compile(r'^([0-9a-f]{2}\.){11}[0-9a-f]{2}\|[0-9a-f]{1,2}(\.[0-9a-f]{1,2}){3}$')
PREFIX_RE = re.compile(r'^([0-9a-f]{2}\.){11}[0-9a-f]{2}$')
TIME_RE = re.compile(r'^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}\.\d{9}$')

# The name a type another type is built from is stored under, and the XTypes discriminator of a
# complete TypeIdentifier and of a complete TypeObject. Both come from *DDS Record & Replay*.
DEPENDENCY_PREFIX = '__dep__/'
EK_COMPLETE = 0xF2

# Encapsulation identifiers a CDR payload may legitimately start with.
VALID_ENCAPSULATIONS = {0x0000, 0x0001, 0x0002, 0x0003,
                        0x0006, 0x0007, 0x0008, 0x0009,
                        0x000a, 0x000b, 0x000c, 0x000d}


class Failure(Exception):
    pass


class Checker:
    def __init__(self):
        self.checks = 0
        self.failures = []

    def check(self, label, condition, detail=''):
        self.checks += 1
        if condition:
            print('  ok   %s' % label)
        else:
            print('  FAIL %s%s' % (label, (' -- ' + detail) if detail else ''))
            self.failures.append(label)

    def equal(self, label, actual, expected):
        self.check(label, actual == expected, 'got %r, expected %r' % (actual, expected))


def run_recorder(recorder, db_path, capture, queryable=False, idl=None, idl_include=None):
    """Record a capture and return the recorder's combined output.

    idl and idl_include take a single path or a list of them, each passed with its own flag and
    in the order given.
    """
    command = [recorder, '-db', db_path]
    if queryable:
        command.append('-queryable')
    for path in ([idl] if isinstance(idl, str) else (idl or [])):
        command += ['-idl', path]
    for path in ([idl_include] if isinstance(idl_include, str) else (idl_include or [])):
        command += ['-idl-include', path]
    command.append(capture)
    completed = subprocess.run(command, capture_output=True, text=True)
    return completed.stdout + completed.stderr


def exit_status(recorder, *args):
    """Run the recorder with these arguments and return its process exit status."""
    completed = subprocess.run([recorder] + list(args), capture_output=True, text=True)
    return completed.returncode


def stdout(recorder, *args):
    """Run the recorder with these arguments and return what it printed on stdout."""
    completed = subprocess.run([recorder] + list(args), capture_output=True, text=True)
    return completed.stdout


def packets(output):
    match = re.search(r'Number of processed RTPS packets:\s*(\d+)', output)
    return int(match.group(1)) if match else None


def errors(output):
    return sorted({line for line in output.splitlines() if line.startswith('ERROR')})


def _objects(db_path, kind):
    connection = sqlite3.connect('file:%s?mode=ro' % db_path, uri=True)
    try:
        return {row[0] for row in connection.execute(
            "SELECT name FROM sqlite_master WHERE type = ? AND name NOT LIKE 'sqlite_%'",
            (kind,))}
    finally:
        connection.close()


def tables(db_path):
    return _objects(db_path, 'table')


def views(db_path):
    return _objects(db_path, 'view')


def indices(db_path):
    return _objects(db_path, 'index')


def query(db_path, sql, parameters=()):
    connection = sqlite3.connect('file:%s?mode=ro' % db_path, uri=True)
    try:
        return list(connection.execute(sql, parameters))
    finally:
        connection.close()


def one(db_path, sql, parameters=()):
    return query(db_path, sql, parameters)[0][0]


def decoded(column):
    """What an XTypes column of the Types table holds, or None when it is not valid base64."""
    try:
        return base64.b64decode(column or '', validate=True)
    except Exception:
        return None


def is_complete_identifier(identifier):
    """A complete TypeIdentifier: the discriminator, the 14 byte hash, and a byte of padding.

    TypeIdentifier is a final type, so it carries no DHEADER, and the recorder pads what it
    stores up to a multiple of four bytes.
    """
    return (identifier is not None and len(identifier) == 16
            and identifier[0] == EK_COMPLETE)


def is_complete_object(type_object):
    """A complete TypeObject: an XCDRv2 DHEADER, the discriminator, and up to three pad bytes.

    TypeObject is an appendable type, so XCDRv2 puts the length of everything after it in a
    four byte header. Little endian because the recorder serializes in the endianness of the
    machine and everything this suite runs on is little endian.
    """
    if type_object is None or len(type_object) < 8 or type_object[4] != EK_COMPLETE:
        return False
    length = struct.unpack('<I', type_object[:4])[0] + 4
    return length <= len(type_object) <= length + 3


def hashes_to(identifier, type_object):
    """Whether the TypeIdentifier is the hash of the TypeObject, as XTypes defines it.

    The equivalence hash is the first 14 bytes of the MD5 of the serialized TypeObject, taken
    before the padding the recorder adds, so the four possible paddings are tried. Nothing but
    the object the identifier was computed from can satisfy this, which is what makes it worth
    asserting: it ties the two columns together and pins the serialization down to the byte.
    """
    if not is_complete_identifier(identifier) or not type_object:
        return False
    return any(hashlib.md5(type_object[:len(type_object) - trim]).digest()[:14] == identifier[1:15]
               for trim in range(4))


def check_xtypes_columns(checker, db, label, described, dependencies=None):
    """The Types rows hold the XTypes description the replayer and the monitor decode.

    'described' names the types the -idl file declared; every other row is a type the recorder
    only ever saw announced, and keeps both columns empty. 'dependencies' is how many rows of
    types another type is built from are expected, or None to leave that unasserted.
    """
    rows = query(db, 'SELECT name, information, object FROM Types')
    deps = [r for r in rows if r[0].startswith(DEPENDENCY_PREFIX)]

    checker.equal('%s: exactly the types the -idl file declares are described' % label,
                  sorted(r[0] for r in rows
                         if r[1] and not r[0].startswith(DEPENDENCY_PREFIX)),
                  sorted(described))

    empty = [r[0] for r in rows if not r[1]]
    checker.check('%s: a type the -idl file does not declare leaves both columns empty' % label,
                  all(r[2] == '' for r in rows if not r[1]),
                  'rows with an object but no information: %s' % empty[:3])

    bad = [r[0] for r in rows if r[1] and not is_complete_identifier(decoded(r[1]))]
    checker.check('%s: information holds a complete TypeIdentifier' % label, not bad,
                  'types %s' % bad[:3])

    bad = [r[0] for r in rows if r[2] and not is_complete_object(decoded(r[2]))]
    checker.check('%s: object holds a complete TypeObject' % label, not bad,
                  'types %s' % bad[:3])

    bad = [r[0] for r in rows if r[1] and not hashes_to(decoded(r[1]), decoded(r[2]))]
    checker.check('%s: every TypeIdentifier is the hash of the TypeObject beside it' % label,
                  not bad, 'types %s' % bad[:3])

    bad = [r[0] for r in deps if r[0] != DEPENDENCY_PREFIX + r[1]]
    checker.check('%s: every dependency is keyed by its own TypeIdentifier' % label, not bad,
                  'rows %s' % bad[:3])

    if dependencies is not None:
        checker.equal('%s: rows for the types the described ones are built from' % label,
                      len(deps), dependencies)

    checker.equal('%s: no topic names a dependency row as its data type' % label,
                  one(db, "SELECT COUNT(*) FROM Topics WHERE type LIKE '" + DEPENDENCY_PREFIX
                      + "%'"), 0)


def capture_idl(name):
    """The IDL file that sits beside a capture, or None when it has none."""
    path = os.path.join(CAPTURES, name + '.idl')
    return path if os.path.exists(path) else None


def require_fixture(checker, *paths):
    """Asserts that the fixture files exist, and says whether the caller may go on.

    Every fixture is committed, so a missing one is a failure rather than a reason to assert
    less. Skipping quietly is how this suite once lost twenty assertions with nothing going red,
    which is the whole reason this is an assertion and not an `if` that returns.
    """
    missing = [os.path.basename(path) for path in paths if not os.path.exists(path)]
    checker.check('the fixture files are present: %s'
                  % ', '.join(os.path.basename(path) for path in paths),
                  not missing, 'missing %s' % missing)
    return not missing


def seconds_between(first, second):
    """Distance in seconds between two 'YYYY-MM-DD HH:MM:SS.nnnnnnnnn' stamps."""
    fmt = '%Y-%m-%d %H:%M:%S'
    a = datetime.datetime.strptime(first[:19], fmt)
    b = datetime.datetime.strptime(second[:19], fmt)
    return abs((a - b).total_seconds())


def check_helloworld_default(checker, recorder, workdir):
    print('\n== HelloWorld.pcap, default schema ==')
    db = os.path.join(workdir, 'hw_default.db')
    output = run_recorder(recorder, db, HELLOWORLD, idl=HELLOWORLD_IDL)

    if not os.path.exists(db):
        raise Failure('the recorder produced no database:\n' + output)

    checker.equal('processed 147 RTPS packets', packets(output), 147)
    checker.check('the recorder logged no error', not errors(output),
                  '; '.join(errors(output)[:3]))

    found = tables(db)
    checker.equal('exactly the 6 Record & Replay tables', found, MONITOR_TABLES)
    checker.check('none of the tables removed with TypeCode',
                  not (found & REMOVED_TABLES), 'found %s' % sorted(found & REMOVED_TABLES))
    checker.check('-queryable tables absent without the option',
                  not (found & QUERYABLE_TABLES),
                  'found %s' % sorted(found & QUERYABLE_TABLES))
    checker.check('the Messages index is created',
                  'Messages_topic_time' in indices(db), 'found %s' % sorted(indices(db)))

    if not (MONITOR_TABLES <= found):
        raise Failure('the Record & Replay schema is missing, cannot check content')

    rows = query(db, 'SELECT writer_guid, sequence_number, data_json, data_cdr, '
                     'data_cdr_size, topic, type, key, log_time, publish_time '
                     'FROM Messages ORDER BY sequence_number')
    checker.equal('Messages has 30 rows (31 transmissions, 1 duplicate seq)', len(rows), 30)

    bad_size = [r[1] for r in rows if r[4] != len(r[3] or b'') or r[4] <= 0]
    checker.check('data_cdr_size == length(data_cdr) and > 0 everywhere',
                  not bad_size, 'sequence numbers %s' % bad_size[:5])

    bad_encap = [r[1] for r in rows
                 if len(r[3] or b'') < 4
                 or int.from_bytes(r[3][:2], 'big') not in VALID_ENCAPSULATIONS]
    checker.check('data_cdr starts with a valid encapsulation id',
                  not bad_encap, 'sequence numbers %s' % bad_encap[:5])

    checker.check('data_json is empty everywhere',
                  all(r[2] == '' for r in rows),
                  'distinct values %s' % sorted({r[2] for r in rows})[:3])
    # Empty, not '{}': the replayer treats a non-empty key as the instance key and would put
    # every sample of a keyed topic on one instance.
    checker.check('key is empty everywhere', all(r[7] == '' for r in rows),
                  'distinct values %s' % sorted({r[7] for r in rows})[:3])

    checker.equal('writer_guid is the expected GUID',
                  sorted({r[0] for r in rows}),
                  ['c0.a8.01.0c.00.00.19.04.00.00.00.01|80.0.0.3'])
    checker.check('writer_guid matches the Fast DDS text format',
                  all(GUID_RE.match(r[0]) for r in rows))

    # A raw RTPS fraction bound as nanoseconds would render 10 decimals, not 9, and could roll
    # the second over. Both the width and the distance below catch that.
    checker.check('log_time / publish_time are fixed-width with 9 decimals',
                  all(TIME_RE.match(r[8]) and TIME_RE.match(r[9]) for r in rows),
                  'e.g. %r / %r' % (rows[0][8], rows[0][9]) if rows else '')
    skewed = [r[1] for r in rows if seconds_between(r[8], r[9]) > 60]
    checker.check('publish_time stays within a minute of log_time '
                  '(catches a missed fraction->nanos conversion)',
                  not skewed, 'sequence numbers %s' % skewed[:5])

    checker.equal('sequence numbers are 1..30',
                  sorted(r[1] for r in rows), list(range(1, 31)))
    checker.equal('topic / type on every row',
                  sorted({(r[5], r[6]) for r in rows}),
                  [('Example HelloWorld', 'HelloWorld')])

    topics = query(db, 'SELECT name, type, qos, is_ros2_topic FROM Topics')
    checker.equal('one Topics row', len(topics), 1)
    if topics:
        checker.equal('Topics identifies the topic',
                      topics[0][:2], ('Example HelloWorld', 'HelloWorld'))
        checker.equal('is_ros2_topic', topics[0][3], 'false')

    types = query(db, 'SELECT name, information, object, is_ros2_type, idl FROM Types')
    checker.equal('one Types row', len(types), 1)
    if types:
        checker.equal('Types name', types[0][0], 'HelloWorld')
        checker.check('Types.idl holds the IDL read from the -idl file',
                      'struct HelloWorld' in (types[0][4] or ''),
                      'got %r' % (types[0][4],))

    # HelloWorld is built from nothing but primitives and a string, so it needs no row but its
    # own; a type that is not flat is checked by check_type_objects below.
    check_xtypes_columns(checker, db, 'HelloWorld', {'HelloWorld'}, dependencies=0)

    checker.equal('Partitions holds the single empty partition',
                  query(db, 'SELECT name FROM Partitions'), [('',)])
    checker.equal('TopicsPartitions has 1 row',
                  one(db, 'SELECT COUNT(*) FROM TopicsPartitions'), 1)
    checker.equal('MessagesPartitions has 30 rows',
                  one(db, 'SELECT COUNT(*) FROM MessagesPartitions'), 30)


def check_no_idl(checker, recorder, workdir):
    """Without -idl the recording still happens; it just carries no type description."""
    print('\n== HelloWorld.pcap without -idl: recorded, but no type description ==')
    db = os.path.join(workdir, 'hw_noidl.db')
    output = run_recorder(recorder, db, HELLOWORLD)

    if not os.path.exists(db) or not (MONITOR_TABLES <= tables(db)):
        checker.check('the Record & Replay schema was produced', False)
        return

    checker.equal('processed 147 RTPS packets', packets(output), 147)
    checker.equal('Messages still has 30 rows', one(db, 'SELECT COUNT(*) FROM Messages'), 30)
    checker.equal('Types.idl is empty without -idl',
                  [r[0] for r in query(db, 'SELECT idl FROM Types')], [''])
    # The TypeIdentifier and the TypeObject are generated from the data type the -idl file
    # declares, so without that file there is nothing to generate them from either.
    checker.equal('the XTypes columns are empty without -idl',
                  query(db, 'SELECT information, object FROM Types'), [('', '')])

    print('\n== HelloWorld.pcap with -queryable but no -idl: no data table ==')
    qdb = os.path.join(workdir, 'hw_q_noidl.db')
    run_recorder(recorder, qdb, HELLOWORLD, queryable=True)
    if os.path.exists(qdb) and QUERYABLE_TABLES <= tables(qdb):
        checker.equal('DataTables is empty', one(qdb, 'SELECT COUNT(*) FROM DataTables'), 0)
        checker.equal('Messages is still complete',
                      one(qdb, 'SELECT COUNT(*) FROM Messages'), 30)
        checker.check('no per-topic table was created',
                      not (tables(qdb) - MONITOR_TABLES - QUERYABLE_TABLES),
                      'found %s' % sorted(tables(qdb) - MONITOR_TABLES - QUERYABLE_TABLES))
    else:
        checker.check('the -queryable schema was produced without -idl', False)


def check_type_objects(checker, recorder, workdir):
    """A type built from other types is stored with every type it needs to be rebuilt.

    A TypeObject names the types of its members by TypeIdentifier rather than describing them, so
    the row of the topic's own type is not enough on its own: the types it is built from get a row
    each, keyed by their own TypeIdentifier behind DEPENDENCY_PREFIX, the way *DDS Record &
    Replay* stores them. The two fixtures below are the ones that are not flat.
    """
    print('\n== types built from other types carry the types they need ==')

    # RecursiveStructs -> LevelOne -> LevelTwo, and CompletypeInSequence -> the sequence alias
    # -> Estructura: two types apiece, since the dependencies are followed all the way down.
    for name, described, dependencies in (('recursive_structs', 'RecursiveStructs', 2),
                                          ('complextype_in_sequence', 'CompletypeInSequence', 2)):
        capture = os.path.join(CAPTURES, name + '.pcap')
        idl = os.path.join(CAPTURES, name + '.idl')

        if not require_fixture(checker, capture, idl):
            continue

        db = os.path.join(workdir, name + '_types.db')
        output = run_recorder(recorder, db, capture, idl=idl)

        if not os.path.exists(db) or not (MONITOR_TABLES <= tables(db)):
            checker.check('%s: the Record & Replay schema was produced' % name, False)
            continue

        checker.check('%s: generating the type objects logged no error' % name, not errors(output),
                      '; '.join(errors(output)[:2]))
        check_xtypes_columns(checker, db, name, {described}, dependencies=dependencies)

        # The dependencies are extra rows in Types; nothing else in the schema may notice them.
        checker.equal('%s: the topic still names the type the traffic announced' % name,
                      [r[0] for r in query(db, 'SELECT type FROM Topics')], [described])
        checker.equal('%s: every message still names that type' % name,
                      [r[0] for r in query(db, 'SELECT DISTINCT type FROM Messages')], [described])


def check_queryable_integrity(checker, db, name, expected_messages, expected_captures):
    """The -queryable tables must be consistent with the Record & Replay ones."""
    found = tables(db)
    checker.check('%s: Record & Replay tables kept beside the queryable ones' % name,
                  MONITOR_TABLES <= found,
                  'missing %s' % sorted(MONITOR_TABLES - found))
    checker.check('%s: the four queryable tables present' % name,
                  QUERYABLE_TABLES <= found,
                  'missing %s' % sorted(QUERYABLE_TABLES - found))
    if not (MONITOR_TABLES <= found and QUERYABLE_TABLES <= found):
        return

    actual_messages = one(db, 'SELECT COUNT(*) FROM Messages')
    actual_captures = one(db, 'SELECT COUNT(*) FROM MessagesCapture')
    checker.equal('%s: Messages rows' % name, actual_messages, expected_messages)
    checker.equal('%s: MessagesCapture rows (one per packet seen)' % name,
                  actual_captures, expected_captures)

    # Both operands must come from the database: comparing the two expectations to each other
    # cannot fail, and that is what let a dropped transmission go unnoticed.
    checker.check('%s: MessagesCapture never loses a transmission' % name,
                  actual_captures >= actual_messages,
                  'MessagesCapture=%d Messages=%d' % (actual_captures, actual_messages))
    orphaned = one(db, 'SELECT COUNT(*) FROM Messages m WHERE NOT EXISTS ('
                       'SELECT 1 FROM MessagesCapture mc '
                       'WHERE mc.writer_guid = m.writer_guid '
                       'AND mc.sequence_number = m.sequence_number)')
    checker.equal('%s: every sample has at least one packet recorded' % name, orphaned, 0)

    # One RTPS packet carries several submessages and the recorder calls back once per DATA
    # submessage with the same packet number, so keying either table on packet_id alone silently
    # drops every submessage after the first.
    for packet_table in ('DiscoveryMessages', 'MessagesCapture'):
        ddl = one(db, "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = ?",
                  (packet_table,)) or ''
        checker.check('%s: %s does not key on packet_id alone' % (name, packet_table),
                      'packet_id INTEGER PRIMARY KEY' not in ddl.replace('\n', ' '),
                      ddl[:90])

    # Referential integrity. Foreign keys are declared but not enforced, so check them here.
    dangling = one(db, 'SELECT COUNT(*) FROM MessagesCapture mc LEFT JOIN Messages m '
                       'USING (writer_guid, sequence_number) WHERE m.writer_guid IS NULL')
    checker.equal('%s: every MessagesCapture row points at a Messages row' % name, dangling, 0)

    dangling = one(db, 'SELECT COUNT(*) FROM Endpoints e LEFT JOIN Topics t '
                       'ON t.name = e.topic AND t.type = e.type WHERE t.name IS NULL')
    checker.equal('%s: every Endpoints row points at a Topics row' % name, dangling, 0)

    dangling = one(db, 'SELECT COUNT(*) FROM DiscoveryMessages d LEFT JOIN Endpoints e '
                       'ON e.guid = d.endpoint_guid WHERE e.guid IS NULL')
    checker.equal('%s: every DiscoveryMessages row points at an Endpoints row' % name,
                  dangling, 0)

    dangling = one(db, 'SELECT COUNT(*) FROM DataTables dt LEFT JOIN Topics t '
                       'ON t.name = dt.topic AND t.type = dt.type WHERE t.name IS NULL')
    checker.equal('%s: every DataTables row points at a Topics row' % name, dangling, 0)

    # Endpoints.guid is spelled like Messages.writer_guid, which is what makes them joinable.
    guids = [r[0] for r in query(db, 'SELECT guid FROM Endpoints')]
    checker.check('%s: Endpoints.guid uses the Messages.writer_guid format' % name,
                  guids and all(GUID_RE.match(g) for g in guids), 'got %s' % guids[:2])
    kinds = {r[0] for r in query(db, 'SELECT kind FROM Endpoints')}
    checker.check('%s: Endpoints.kind is DataWriter or DataReader' % name,
                  kinds <= {'DataWriter', 'DataReader'}, 'got %s' % sorted(kinds))
    checker.check('%s: every writer in Messages was announced' % name,
                  one(db, 'SELECT COUNT(*) FROM (SELECT DISTINCT writer_guid FROM Messages '
                          'EXCEPT SELECT guid FROM Endpoints)') == 0)

    prefixes = [r[0] for r in query(db, 'SELECT dst_guid_prefix FROM DiscoveryMessages '
                                        'WHERE dst_guid_prefix IS NOT NULL')]
    checker.check('%s: dst_guid_prefix is a bare GuidPrefix' % name,
                  all(PREFIX_RE.match(p) for p in prefixes), 'got %s' % prefixes[:2])

    checker.check('%s: the MessagesCapture index is created' % name,
                  'MessagesCapture_message' in indices(db))

    # Every table named in DataTables must exist, and have a flat view beside it.
    named = [r[0] for r in query(db, 'SELECT table_name FROM DataTables')]

    # Asserted first because an empty list would satisfy every check below it without reading
    # anything: no missing table, no duplicate name, no missing view, no orphan row. Every caller
    # records a fixture whose data type is known, so there is always at least one table.
    checker.check('%s: DataTables registered at least one table' % name, bool(named),
                  'DataTables is empty')

    missing = [t for t in named if t not in found]
    checker.check('%s: every DataTables row names a table that exists' % name,
                  not missing, 'missing %s' % missing)

    # The qos column is YAML the replayer loads and applies as the discovered QoS, so the four
    # keys have to be there and each has to be a boolean it can read back.
    qos_rows = [r[0] for r in query(db, 'SELECT qos FROM Topics')]
    checker.check('%s: Topics.qos carries the four keys the replayer reads' % name,
                  qos_rows and all(
                      sorted(line.split(':')[0] for line in row.splitlines()) ==
                      ['durability', 'keyed', 'ownership', 'reliability'] for row in qos_rows),
                  'got %r' % (qos_rows[:1],))
    checker.check('%s: every Topics.qos value is a YAML boolean' % name,
                  all(line.split(': ')[1] in ('true', 'false')
                      for row in qos_rows for line in row.splitlines()),
                  'got %r' % (qos_rows[:1],))

    # Keyedness is read from the entityKind nibble of the endpoint's EntityId_t (RTPS 2.5,
    # 9.3.1.2), so the qos column and the GUID recorded in Endpoints have to agree.
    ENTITY_WITH_KEY = {0x02, 0x07}
    ENTITY_NO_KEY = {0x03, 0x04}
    for topic, topic_qos in query(db, 'SELECT name, qos FROM Topics'):
        nibbles = {int(guid.split('|')[1].split('.')[-1], 16) & 0x0f
                   for (guid,) in query(db, 'SELECT guid FROM Endpoints WHERE topic = ?',
                                        (topic,))}
        with_key = nibbles & ENTITY_WITH_KEY
        no_key = nibbles & ENTITY_NO_KEY
        if not (with_key or no_key) or (with_key and no_key):
            # No endpoint states it, or they disagree and the DataWriter decides.
            continue
        checker.equal('%s: keyed agrees with the entityKind of %s' % (name, topic),
                      'keyed: true' in topic_qos, bool(with_key))

    # Two topics whose names sanitize alike, or one topic's table and another topic's child table,
    # must never land on the same name: the tables are dropped before being created, so the loser
    # of such a race would have its rows destroyed and both would be listed under one name.
    checker.equal('%s: no two DataTables rows share a table name' % name,
                  len(named), len(set(named)))
    existing = sorted(t for t in found if t.startswith('Data_'))
    checker.equal('%s: DataTables lists exactly the Data_ tables present' % name,
                  sorted(named), existing)
    present_views = views(db)
    viewless = [t for t in named if (t + '_flat') not in present_views]
    checker.check('%s: every data table has its _flat view' % name,
                  not viewless, 'missing views for %s' % viewless)

    # Every data row must anchor to a message. Summed over the tables and asserted once, so the
    # assertion itself reads the database: reporting True after a loop leaves it passing when the
    # loop did not run, and the early return it needed also skipped whatever came after.
    orphans = {}

    for table in named:
        count = one(db, 'SELECT COUNT(*) FROM "%s" d LEFT JOIN Messages m '
                        'USING (writer_guid, sequence_number) '
                        'WHERE m.writer_guid IS NULL' % table)
        if count:
            orphans[table] = count

    checker.equal('%s: every data row anchors to a Messages row' % name, orphans, {})


def check_helloworld_queryable(checker, recorder, workdir):
    print('\n== HelloWorld.pcap, -queryable ==')
    db = os.path.join(workdir, 'hw_queryable.db')
    output = run_recorder(recorder, db, HELLOWORLD, queryable=True, idl=HELLOWORLD_IDL)

    if not os.path.exists(db):
        raise Failure('the recorder produced no database:\n' + output)

    checker.equal('processed 147 RTPS packets', packets(output), 147)
    checker.check('the recorder logged no error', not errors(output),
                  '; '.join(errors(output)[:3]))

    check_queryable_integrity(checker, db, 'HelloWorld', 30, 31)

    if not (QUERYABLE_TABLES <= tables(db)):
        return

    checker.equal('exactly one duplicated transmission is kept',
                  one(db, 'SELECT COUNT(*) FROM (SELECT writer_guid, sequence_number '
                          'FROM MessagesCapture GROUP BY 1, 2 HAVING COUNT(*) > 1)'), 1)
    checker.equal('two endpoints announced', one(db, 'SELECT COUNT(*) FROM Endpoints'), 2)

    data = query(db, "SELECT table_name FROM DataTables WHERE member_path = ''")
    checker.equal('one root data table', len(data), 1)
    if data:
        table = data[0][0]
        checker.equal('the data table holds one row per message',
                      one(db, 'SELECT COUNT(*) FROM "%s"' % table), 30)
        columns = [d[1] for d in query(db, 'PRAGMA table_info("%s")' % table)]
        checker.equal('the data table is keyed on the message and holds the members',
                      columns, ['writer_guid', 'sequence_number', 'counter', 'message'])
        flat = [d[1] for d in query(db, 'PRAGMA table_info("%s_flat")' % table)]
        checker.equal('the flat view joins Messages back on',
                      flat[:4], ['log_time', 'publish_time', 'topic', 'type'])
        checker.equal('the flat view returns one row per message',
                      one(db, 'SELECT COUNT(*) FROM "%s_flat"' % table), 30)


def check_complextype_in_sequence(checker, recorder, workdir):
    """A sequence of a user type is representable now; it never was under TypeCode."""
    capture = os.path.join(CAPTURES, 'complextype_in_sequence.pcap')
    idl = os.path.join(CAPTURES, 'complextype_in_sequence.idl')

    print('\n== complextype_in_sequence.pcap: a sequence of structs gets tables ==')

    if not require_fixture(checker, capture, idl):
        return
    db = os.path.join(workdir, 'cts_queryable.db')
    output = run_recorder(recorder, db, capture, queryable=True, idl=idl)

    if not os.path.exists(db):
        checker.check('the recorder produced a database', False)
        return

    checker.check('the recorder logged no error', not errors(output),
                  '; '.join(errors(output)[:3]))
    check_queryable_integrity(checker, db, 'complextype_in_sequence', 13, 13)

    if not (QUERYABLE_TABLES <= tables(db)):
        return

    rows = query(db, 'SELECT member_path, table_name FROM DataTables ORDER BY member_path')
    checker.equal('a root table and one for the sequence member',
                  [r[0] for r in rows], ['', 'seq'])
    if len(rows) == 2:
        root, child = rows[0][1], rows[1][1]
        checker.equal('the root table holds one row per message',
                      one(db, 'SELECT COUNT(*) FROM "%s"' % root), 13)
        columns = [d[1] for d in query(db, 'PRAGMA table_info("%s")' % root)]
        checker.equal('the root table holds only the key, the type has no scalar member',
                      columns, ['writer_guid', 'sequence_number'])
        child_columns = [d[1] for d in query(db, 'PRAGMA table_info("%s")' % child)]
        checker.equal('the element struct is flattened beside the index',
                      child_columns,
                      ['writer_guid', 'sequence_number', 'index_0', 'id', 'msg'])
        checker.check('the sequence elements were stored',
                      one(db, 'SELECT COUNT(*) FROM "%s"' % child) > 13,
                      'got %d' % one(db, 'SELECT COUNT(*) FROM "%s"' % child))


def check_unions(checker, recorder, workdir):
    """Every branch of a union must reach its own columns, chosen by the discriminator."""
    capture = os.path.join(CAPTURES, 'unions.pcap')
    idl = os.path.join(CAPTURES, 'unions.idl')

    print('\n== unions.pcap: each branch reaches its own columns ==')

    if not require_fixture(checker, capture, idl):
        return
    db = os.path.join(workdir, 'unions_queryable.db')
    output = run_recorder(recorder, db, capture, queryable=True, idl=idl)

    if not os.path.exists(db):
        checker.check('the recorder produced a database', False)
        return

    checker.check('the recorder logged no error', not errors(output),
                  '; '.join(errors(output)[:3]))
    check_queryable_integrity(checker, db, 'unions', 47, 47)

    if not (QUERYABLE_TABLES <= tables(db)):
        return

    root = query(db, "SELECT table_name FROM DataTables WHERE member_path = ''")
    if not root:
        checker.check('unions has a root data table', False)
        return
    table = root[0][0]

    checker.equal('every message reached the data table',
                  one(db, 'SELECT COUNT(*) FROM "%s"' % table), 47)

    columns = [d[1] for d in query(db, 'PRAGMA table_info("%s")' % table)]
    checker.check('the discriminator has a column of its own',
                  'u_n_i_o_n_discriminator' in columns, 'got %s' % columns)

    branches = query(db, 'SELECT u_n_i_o_n_discriminator, COUNT(*) FROM "%s" '
                         'GROUP BY 1 ORDER BY 1' % table)
    checker.check('more than one branch was taken', len(branches) > 1,
                  'got %s' % branches)
    checker.equal('the branch counts add up to the message count',
                  sum(r[1] for r in branches), 47)

    # A row must fill the columns of the branch it took and leave the others NULL.
    mixed = one(db, 'SELECT COUNT(*) FROM "%s" '
                    'WHERE u_n_i_o_n_message IS NOT NULL '
                    'AND u_n_i_o_n_ins_ulo IS NOT NULL' % table)
    checker.equal('no row fills two branches at once', mixed, 0)


def check_shape_capture(checker, recorder, workdir):
    """The Shapes capture, which is the only fixture that exercises several things at once.

    It is the only one with a keyed data type, the only one with more than one topic, and the only
    one where two topics share a single data type. Each of those is a case the schema has to
    survive: keyedness is read from the entityKind of an endpoint, table names have to stay
    distinct across topics, and one described type has to yield a table per topic rather than a
    table per type. Most of its topics are the Fast DDS statistics ones, announced but never
    written to, so a topic without a single sample still has to be recorded rather than dropped.

    It is also the capture kept for the '-idl' path, since it announces no type of its own.
    """
    capture = os.path.join(CAPTURES, 'shape.pcapng')
    idl = os.path.join(CAPTURES, 'Shape.idl')
    print('\n== shape.pcapng: -idl fills Types.idl ==')

    if not require_fixture(checker, capture, idl):
        return

    without = os.path.join(workdir, 'shape_noidl.db')
    run_recorder(recorder, without, capture)
    withidl = os.path.join(workdir, 'shape_idl.db')
    output = run_recorder(recorder, withidl, capture, idl=idl)

    checker.equal('processed 1350 RTPS packets', packets(output), 1350)

    for path in (without, withidl):
        if not os.path.exists(path) or not (MONITOR_TABLES <= tables(path)):
            checker.check('the Record & Replay schema was produced for shape.pcapng', False)
            return

    square = query(without, "SELECT name, type FROM Topics WHERE name = 'Square'")
    checker.equal('Square topic is discovered without any IDL',
                  square, [('Square', 'ShapeType')])

    checker.equal('Types.idl is empty without -idl',
                  [r[0] for r in query(without, "SELECT idl FROM Types "
                                                "WHERE name = 'ShapeType'")], [''])
    checker.equal('the XTypes columns are empty without -idl',
                  query(without, "SELECT information, object FROM Types "
                                 "WHERE name = 'ShapeType'"), [('', '')])

    info_with = query(withidl, "SELECT idl, information FROM Types WHERE name = 'ShapeType'")
    checker.equal('Types row for ShapeType exists with -idl', len(info_with), 1)
    if info_with:
        checker.check('Types.idl holds the IDL from the file',
                      'struct ShapeType' in (info_with[0][0] or ''),
                      'got %r' % (info_with[0][0],))
        checker.check('the @key annotation survives the round trip',
                      '@key' in (info_with[0][0] or ''), 'got %r' % (info_with[0][0],))
        # The same file is the source of the XTypes description, so the column that stayed
        # empty in the run without -idl above is filled in here.
        checker.check('Types.information holds the TypeIdentifier the -idl file made',
                      is_complete_identifier(decoded(info_with[0][1])),
                      'got %r' % (info_with[0][1],))

    checker.equal('the two runs agree on the topic set',
                  one(without, 'SELECT COUNT(*) FROM Topics'),
                  one(withidl, 'SELECT COUNT(*) FROM Topics'))

    print('\n== shape.pcapng, -queryable: keyed types, several topics, one shared type ==')
    qdb = os.path.join(workdir, 'shape_queryable.db')
    qoutput = run_recorder(recorder, qdb, capture, queryable=True, idl=idl)

    if not os.path.exists(qdb):
        checker.check('the queryable schema was produced for shape.pcapng', False)
        return

    checker.check('the queryable run logged no error', not errors(qoutput),
                  '; '.join(errors(qoutput)[:3]))

    # Every sample is transmitted once, so the two counts coincide; what matters here is that
    # they are counted over twenty topics, eighteen of which carry nothing at all.
    check_queryable_integrity(checker, qdb, 'shape', 683, 683)

    if not (QUERYABLE_TABLES <= tables(qdb)):
        return

    checker.equal('20 topics are recorded, although only two carry a sample',
                  one(qdb, 'SELECT COUNT(*) FROM Topics'), 20)
    checker.equal('40 endpoints announced them',
                  one(qdb, 'SELECT COUNT(*) FROM Endpoints'), 40)
    checker.equal('the samples are split between the two Shapes topics',
                  query(qdb, 'SELECT topic, COUNT(*) FROM Messages GROUP BY 1 ORDER BY 1'),
                  [('Circle', 376), ('Square', 307)])

    # The entityKind of an endpoint states keyedness, and every endpoint here is on a keyed
    # topic. No other fixture reaches this path at all.
    checker.equal('every topic is recorded as keyed, from the endpoint entityKind',
                  one(qdb, "SELECT COUNT(*) FROM Topics WHERE qos LIKE '%keyed: true%'"), 20)
    # Square is the one writer announcing volatile durability, so the column is not a constant.
    checker.equal('the durability announced by the writers is recorded',
                  one(qdb, "SELECT COUNT(*) FROM Topics WHERE qos LIKE '%durability: true%'"), 19)
    checker.equal('the topic whose writer is volatile is recorded as such',
                  [r[0] for r in query(qdb, "SELECT name FROM Topics "
                                            "WHERE qos LIKE '%durability: false%'")], ['Square'])

    # Nine of the ten types announced here are Fast DDS statistics types that Shape.idl does not
    # declare, so they are the case that has to keep the XTypes columns empty.
    check_xtypes_columns(checker, qdb, 'shape', {'ShapeType'}, dependencies=0)

    # Only ShapeType is described, so only its topics get a table; the statistics ones keep their
    # samples in Messages as CDR, which here means none at all. Circle and Square are the same
    # type, and each still gets a table of its own: the table follows the topic, not the type.
    checker.equal('only the described topics get a data table, one each',
                  sorted(r[0] for r in query(qdb, "SELECT table_name FROM DataTables "
                                                  "WHERE member_path = ''")),
                  ['Data_Circle', 'Data_Square'])
    for table, topic in (('Data_Circle', 'Circle'), ('Data_Square', 'Square')):
        checker.equal('%s holds exactly the samples Messages has for %s' % (table, topic),
                      one(qdb, 'SELECT COUNT(*) FROM "%s"' % table),
                      one(qdb, "SELECT COUNT(*) FROM Messages WHERE topic = '%s'" % topic))


# name -> (Messages rows, MessagesCapture rows)
REMAINING = {
    'basic_types': (25, 25),
    'recursive_structs': (10, 10),
    'test1': (3, 9),
    'test2': (9, 9),
    'arrays': (23, 23),
    'sequences': (20, 20),
}

# These two build twenty child tables each, so they write by far the most rows. They used to
# dominate the runtime of this script; since the recorder batches its writes into transactions
# they are no longer slow, and --quick saves almost nothing. The flag is kept because a future
# fixture may need it.
SLOW = {'arrays', 'sequences'}


def check_remaining_fixtures(checker, recorder, workdir, quick):
    print('\n== remaining fixtures, both schemas ==')
    for name in sorted(REMAINING):
        if quick and name in SLOW:
            print('  skip %s (--quick)' % name)
            continue

        capture = os.path.join(CAPTURES, name + '.pcap')
        idl = os.path.join(CAPTURES, name + '.idl')

        if not require_fixture(checker, capture, idl):
            continue

        expected_messages, expected_captures = REMAINING[name]

        db = os.path.join(workdir, name + '_default.db')
        output = run_recorder(recorder, db, capture, idl=idl)
        if not os.path.exists(db) or not (MONITOR_TABLES <= tables(db)):
            checker.check('%s: the Record & Replay schema was produced' % name, False)
            continue
        checker.check('%s: the default run logged no error' % name, not errors(output),
                      '; '.join(errors(output)[:2]))
        checker.equal('%s: Messages rows in the default schema' % name,
                      one(db, 'SELECT COUNT(*) FROM Messages'), expected_messages)
        checker.equal('%s: every CDR blob is consistent' % name,
                      one(db, 'SELECT COUNT(*) FROM Messages '
                              'WHERE data_cdr_size != length(data_cdr) '
                              'OR data_cdr_size <= 0'), 0)

        qdb = os.path.join(workdir, name + '_queryable.db')
        qoutput = run_recorder(recorder, qdb, capture, queryable=True, idl=idl)
        if not os.path.exists(qdb):
            checker.check('%s: the queryable schema was produced' % name, False)
            continue
        checker.check('%s: the queryable run logged no error' % name, not errors(qoutput),
                      '; '.join(errors(qoutput)[:2]))
        check_queryable_integrity(checker, qdb, name, expected_messages, expected_captures)
        checker.check('%s: at least one data table was created' % name,
                      one(qdb, 'SELECT COUNT(*) FROM DataTables') > 0)


def project_version():
    """The version project() declares in the top level CMakeLists.txt."""
    with open(os.path.join(REPO, 'CMakeLists.txt')) as cmakelists:
        match = re.search(r'^\s*project\s*\(\s*ni_ddsrecorder\s+VERSION\s+([0-9.]+)',
                          cmakelists.read(), re.MULTILINE)
    if match is None:
        raise Failure('no project() version in CMakeLists.txt')
    return match.group(1)

def check_idl_paths(checker, recorder, workdir, idl_directories=True, idl_preprocessor=True):
    """-idl takes several files and directories, and -idl-include the directories of their includes.

    Loading follows the rules of the DDS Pipe based tools: the first definition of a type wins, a
    path or a type that cannot be loaded is reported and the rest are still used, and only loading
    nothing at all stops the run.

    Two of these depend on the Fast DDS the recorder is built against rather than on the recorder.
    Directories are loaded only by Fast DDS Pro; the public Fast DDS reports one as a path it
    cannot read, so with idl_directories False the directory is checked to be reported and the
    paths beside it still loaded, as the help text says.  -idl-include runs an external
    preprocessor, cpp or MSVC's cl, which has to be on PATH; with idl_preprocessor False the
    checks that need it are skipped.
    """
    print('\n== -idl with several paths, directories and include paths ==')

    with open(HELLOWORLD_IDL) as handle:
        helloworld = handle.read()

    def helloworld_idl(db):
        # A run that loads nothing exits before creating the database: that is a failed check,
        # not a reason to abort the whole suite.
        if not os.path.exists(db):
            return None
        rows = query(db, "SELECT idl FROM Types WHERE name = 'HelloWorld'")
        return rows[0][0] if rows else None

    def write(path, text):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'w') as handle:
            handle.write(text)

    # A directory: every .idl file under it is loaded, however deep, and nothing else is read.
    directory = os.path.join(workdir, 'idl_directory')
    write(os.path.join(directory, 'nested', 'deeper', 'HelloWorld.idl'), helloworld)
    write(os.path.join(directory, 'Other.idl'), 'struct Other\n{\n    double value;\n};\n')
    write(os.path.join(directory, 'README.txt'), 'struct NotIdl { this is not IDL;\n')

    db = os.path.join(workdir, 'idl_directory.db')
    if idl_directories:
        output = run_recorder(recorder, db, HELLOWORLD, idl=directory)
        checker.check('a directory: no error is logged', not errors(output),
                      '; '.join(errors(output)[:2]))
        checker.check('a directory: HelloWorld is loaded from its nested file',
                      'counter' in (helloworld_idl(db) or ''), repr(helloworld_idl(db)))
    else:
        # Without directory support, a directory is a path that cannot be loaded, like a missing
        # file: it is reported, and a file given beside it is still used.
        checker.equal('a directory alone, unsupported: nothing loads and the run fails',
                      exit_status(recorder, '-db', db, '-idl', directory, HELLOWORLD), 1)
        output = run_recorder(recorder, db, HELLOWORLD, idl=[directory, HELLOWORLD_IDL])
        checker.check('a directory, unsupported: it is reported',
                      any('idl_directory' in line for line in errors(output)),
                      '; '.join(errors(output)[:3]))
        checker.check('a directory, unsupported: the file beside it is still loaded',
                      'counter' in (helloworld_idl(db) or ''), repr(helloworld_idl(db)))

    # Several paths, a file and a directory: the types of both are known.
    other = os.path.join(workdir, 'other_only')
    write(os.path.join(other, 'Other.idl'), 'struct Other\n{\n    double value;\n};\n')
    db = os.path.join(workdir, 'idl_several.db')
    output = run_recorder(recorder, db, HELLOWORLD, idl=[os.path.join(other, 'Other.idl'), HELLOWORLD_IDL])
    checker.check('several paths: no error is logged', not errors(output), '; '.join(errors(output)[:2]))
    checker.check('several paths: HelloWorld is loaded from the second one',
                  'counter' in (helloworld_idl(db) or ''), repr(helloworld_idl(db)))

    # An include is resolved through -idl-include, and without it nothing can be loaded.
    wrapper = os.path.join(workdir, 'wrapper', 'Wrapper.idl')
    write(wrapper, '#include "HelloWorld.idl"\n\nstruct Wrapper\n{\n    HelloWorld hello;\n};\n')
    include_dir = os.path.dirname(HELLOWORLD_IDL)

    db = os.path.join(workdir, 'idl_include.db')
    if idl_preprocessor:
        output = run_recorder(recorder, db, HELLOWORLD, idl=wrapper, idl_include=include_dir)
        checker.check('-idl-include: no error is logged', not errors(output),
                      '; '.join(errors(output)[:2]))
        checker.check('-idl-include: the included HelloWorld is loaded',
                      'counter' in (helloworld_idl(db) or ''), repr(helloworld_idl(db)))
    else:
        print('  skip -idl-include loading: no preprocessor on PATH (--no-idl-preprocessor)')
    checker.equal('without -idl-include the include cannot be resolved, and nothing loads',
                  exit_status(recorder, '-db', os.path.join(workdir, 'idl_no_include.db'),
                              '-idl', wrapper, HELLOWORLD), 1)

    # Best effort: a path that cannot be loaded is reported, and the others are still used.
    missing = os.path.join(workdir, 'no_such_file.idl')
    db = os.path.join(workdir, 'idl_missing.db')
    output = run_recorder(recorder, db, HELLOWORLD, idl=[missing, HELLOWORLD_IDL])
    checker.check('a missing path is reported',
                  any('no_such_file.idl' in line for line in errors(output)), '; '.join(errors(output)[:3]))
    checker.equal('a missing path does not stop the recording', packets(output), 147)
    checker.check('a missing path: the other types are still loaded',
                  'counter' in (helloworld_idl(db) or ''), repr(helloworld_idl(db)))

    # The first definition of a type wins, and a different one found later is reported.
    renamed = os.path.join(workdir, 'renamed', 'HelloWorld.idl')
    write(renamed, helloworld.replace('counter', 'renamed_counter'))
    db = os.path.join(workdir, 'idl_first_wins.db')
    output = run_recorder(recorder, db, HELLOWORLD, idl=[renamed, HELLOWORLD_IDL])
    checker.check('the first definition of a type wins',
                  'renamed_counter' in (helloworld_idl(db) or ''), repr(helloworld_idl(db)))
    checker.check('a different later definition is reported',
                  any('Ignoring the data type HelloWorld' in line for line in errors(output)),
                  '; '.join(errors(output)[:3]))

    # Usage errors: an include path is of no use without an IDL path to include from.
    checker.equal('-idl-include without -idl exits 2',
                  exit_status(recorder, '-idl-include', include_dir, HELLOWORLD), 2)
    checker.equal('-idl-include without a value exits 2', exit_status(recorder, '-idl-include'), 2)
    # An option is never taken as the value of the one before it, which would drop it silently.
    checker.equal('-idl-include followed by an option exits 2',
                  exit_status(recorder, '-idl', HELLOWORLD_IDL, '-idl-include', '-queryable', HELLOWORLD), 2)
    checker.equal('-idl followed by an option exits 2',
                  exit_status(recorder, '-idl', '-queryable', HELLOWORLD), 2)


def check_exit_status(checker, recorder, workdir):
    """The exit status has to tell a recording apart from a failure to make one.

    Every path used to return -1, success included, so a script wrapping the recorder had
    nothing to test and the shell's && and || were both wrong.  These checks pin the outcomes
    down: 0 when the run did what was asked, 2 when the command line was not understood, and a
    plain failure otherwise.  Recording zero packets is deliberately a success, because a
    capture holding no RTPS traffic is a valid input.
    """
    print('\n== exit status ==')

    db = os.path.join(workdir, 'exit_status.db')
    checker.equal('a successful recording exits 0',
                  exit_status(recorder, '-db', db, '-idl', HELLOWORLD_IDL, HELLOWORLD), 0)

    checker.equal('-help exits 0', exit_status(recorder, '-help'), 0)

    # -version reports the version project() declares, which installers rely on.
    checker.equal('-version exits 0', exit_status(recorder, '-version'), 0)
    checker.equal('-version prints the project version',
                  stdout(recorder, '-version').strip(), 'ni_ddsrecorder version %s' % project_version())

    # Usage errors: nothing was recorded, and the command line is the reason.
    checker.equal('no arguments exits 2', exit_status(recorder), 2)
    checker.equal('-db without a value exits 2', exit_status(recorder, '-db'), 2)
    checker.equal('-idl without a value exits 2', exit_status(recorder, '-idl'), 2)

    # Failures: the command line was understood, the work could not be done.
    missing = os.path.join(workdir, 'no_such_capture.pcap')
    checker.equal('an unopenable capture exits non-zero, and not as a usage error',
                  exit_status(recorder, '-db', db, missing), 1)

    # An output file that cannot be created is a failure to carry the run out, not a usage
    # error. The recorder used to log it, walk the whole capture with no writer behind it and
    # exit 0 all the same -- and on this path it dereferenced the writer it never built.
    unwritable = os.path.join(workdir, 'no_such_directory', 'out.db')
    checker.equal('a database that cannot be created exits non-zero, and not as a usage error',
                  exit_status(recorder, '-db', unwritable, HELLOWORLD), 1)
    # Fail fast: the count is printed once the capture has been walked, so packets() finding no
    # line at all is what says the run stopped before reading a single packet.
    checker.equal('the capture is not walked when the database could not be created',
                  packets(run_recorder(recorder, unwritable, HELLOWORLD)), None)

    bad_idl = os.path.join(workdir, 'broken.idl')
    with open(bad_idl, 'w') as handle:
        handle.write('struct Broken { this is not IDL;\n')
    checker.equal('an IDL file that does not parse exits non-zero',
                  exit_status(recorder, '-db', db, '-idl', bad_idl, HELLOWORLD), 1)

    # A capture with no RTPS traffic is a valid recording, not a failure. Any file that is a
    # readable pcap but holds nothing we recognise would do; the smallest one to hand is a
    # capture written with a link layer we do read, so this uses an empty pcap built here.
    empty = os.path.join(workdir, 'empty.pcap')
    with open(empty, 'wb') as handle:
        # A classic pcap header, EN10MB, and not a single packet after it.
        handle.write(struct.pack('<IHHiIII', 0xa1b2c3d4, 2, 4, 0, 0, 262144, 1))
    checker.equal('a capture with no RTPS traffic still exits 0',
                  exit_status(recorder, '-db', db, empty), 0)


def main(argv=None):
    parser = argparse.ArgumentParser(
        description='Check the database schema of the Non-Intrusive DDS Recorder.')
    parser.add_argument('-r', '--recorder',
                        default=os.environ.get('DDS_RECORDER', 'ni_ddsrecorder'),
                        help='path to the ni_ddsrecorder binary '
                             '(default: $DDS_RECORDER or ni_ddsrecorder on PATH)')
    parser.add_argument('-k', '--keep', action='store_true',
                        help='keep the generated databases for inspection')
    parser.add_argument('-q', '--quick', action='store_true',
                        help='skip arrays and sequences, the two that write the most rows')
    parser.add_argument('--no-idl-directories', action='store_true',
                        help='the recorder is built against the public Fast DDS, which loads no '
                             'directory given with -idl: check that one is reported instead')
    parser.add_argument('--no-idl-preprocessor', action='store_true',
                        help='skip the -idl-include loading checks, which need the preprocessor '
                             'Fast DDS runs (cpp, or cl on Windows) to be on PATH')
    args = parser.parse_args(argv)

    recorder = args.recorder
    if os.path.sep not in recorder:
        resolved = shutil.which(recorder)
        if resolved is None:
            print('error: %s not found on PATH; pass --recorder or set DDS_RECORDER'
                  % recorder, file=sys.stderr)
            return 2
        recorder = resolved
    if not os.access(recorder, os.X_OK):
        print('error: %s is not executable' % recorder, file=sys.stderr)
        return 2

    print('recorder: %s' % recorder)

    checker = Checker()
    workdir = tempfile.mkdtemp(prefix='schema_check_')
    try:
        check_helloworld_default(checker, recorder, workdir)
        check_no_idl(checker, recorder, workdir)
        check_type_objects(checker, recorder, workdir)
        check_helloworld_queryable(checker, recorder, workdir)
        check_complextype_in_sequence(checker, recorder, workdir)
        check_unions(checker, recorder, workdir)
        check_shape_capture(checker, recorder, workdir)
        check_remaining_fixtures(checker, recorder, workdir, args.quick)
        check_idl_paths(checker, recorder, workdir, idl_directories=not args.no_idl_directories,
                        idl_preprocessor=not args.no_idl_preprocessor)
        check_exit_status(checker, recorder, workdir)
    except Failure as failure:
        print('\nABORTED: %s' % failure, file=sys.stderr)
        return 1
    finally:
        if args.keep:
            print('\ndatabases kept in %s' % workdir)
        else:
            shutil.rmtree(workdir, ignore_errors=True)

    print('\n%d check(s), %d failure(s)' % (checker.checks, len(checker.failures)))
    if checker.failures:
        for label in checker.failures:
            print('  - %s' % label)
        return 1
    print('OK')
    return 0


if __name__ == '__main__':
    sys.exit(main())
