.. add orphan tag when new info added to this file

:orphan:

###################
Forthcoming Version
###################

This release adds support for capture files whose link layer is not Ethernet:

* Loopback captures using the ``NULL`` and ``LOOP`` link layers, produced by the loopback interfaces of macOS, the
  BSDs and Windows.
* Captures taken on the Linux ``any`` pseudo-interface, which use the *Linux cooked capture* link layers
  ``LINUX_SLL`` and ``LINUX_SLL2``.
* Captures stored with no link layer header, using the ``RAW`` link layer.

The link layer of the capture file is now inspected when the file is opened, and a capture using an unsupported link
layer is reported instead of being processed as if it contained no RTPS traffic.

The database schema has changed.
A recording now always contains the *eProsima DDS Record & Replay* schema, whatever the arguments.
Each sample is stored as its raw CDR payload, so no data type is required at all: a topic for which no IDL file was
supplied is recorded like any other.
See :ref:`user_manual_monitor_schema`.

``-queryable`` no longer selects a different schema; it adds tables to that one.
It keeps the *DDS Record & Replay* tables, so a recording made with it can still be replayed, and puts beside them:

* One table per DDS Topic, with one column per data type member, keyed on ``(writer_guid, sequence_number)`` so each
  row points back at its ``Messages`` row. A ``_flat`` view joins the two back together.
* ``DataTables``, a registry naming those tables, so the substitution that turns a topic name into an SQL identifier
  never has to be reproduced by hand, and two topics that would collide no longer overwrite each other.
* ``Endpoints``, ``DiscoveryMessages`` and ``MessagesCapture``, holding what the capture reveals and the
  *DDS Record & Replay* schema has no column for: which packet carried which sample, and between which addresses.

See :ref:`user_manual_database_structure`.

``MessagesCapture`` keeps every transmission of a sample.
A sample seen twice, because it traveled both as multicast and as unicast or because the writer repaired it, was
previously counted as a duplicate and discarded; it is now a row of its own.

Support for TypeCode has been removed.
The vendor specific TypeCode parameter of the endpoint announcements is no longer read, and the data types now come
from the file given with ``-idl``, which is the only source.
A capture recorded without one is still complete: it simply carries no type description and gets no per-topic table.

The new ``-version`` argument prints the version, as ``ni_ddsrecorder version X.Y.Z``, and exits.

The exit status now reports the outcome of the run.
Previously the same non-zero value was returned after a successful run and after a failure, so a script wrapping the
application could not tell them apart.
A run that processed the capture now exits ``0``, a command line that could not be understood exits ``2``, and a
failure to carry out the run exits ``1``.

Sequences and arrays of user defined structures are now supported, and their elements are stored with the members of
the structure flattened into columns.
Member names are emitted as quoted SQL identifiers, so a member named after an SQLite keyword no longer prevents a
topic from being recorded.

The ``Types`` table now carries the XTypes description of each data type.
Its ``information`` and ``object`` columns, left empty until now, hold the complete ``TypeIdentifier`` and
``TypeObject``, each as the base64 of its CDR, which is the encoding *eProsima DDS Record & Replay* writes and
``ddsreplayer`` and the *eProsima DDS Monitor* decode.
Neither is read off the wire: both are generated from the data type declared in the file given with ``-idl``, so a
type that file does not declare still leaves them empty.
A data type built from other types gets a row per type it is built from, so that it can be rebuilt from the recording
alone.
See :ref:`user_manual_monitor_schema`.

The recording can also be written as an :term:`MCAP` file, with the new ``-mcap`` argument in place of ``-db``.
This is the format *eProsima DDS Record & Replay* writes, so the result can be read by the tools that consume its
recordings.
See :ref:`user_manual_mcap_output`.

The MCAP output stores the data types as well, in the ``dynamic_types`` attachment, which is where
*eProsima DDS Record & Replay* keeps the types of an MCAP recording and where ``ddsreplayer`` looks for them.
It holds the same ``TypeIdentifier`` and ``TypeObject`` as the ``Types`` table of the SQL schema, in the
``DynamicTypesCollection`` encoding that *DDS Record & Replay* writes, so a recording made with ``-mcap`` and one made
with ``-db`` describe their types the same way.
See :ref:`user_manual_mcap_output_contents`.

LZ4 and Zstandard are new build dependencies, but only for the MCAP output, which the new ``MCAP_SUPPORT`` CMake
option makes optional: it defaults to ``AUTO``, building the MCAP output when those libraries are available and
leaving it out when they are not.

``-idl`` now accepts **several IDL files and directories**.
It may be repeated, and a directory loads every ``.idl`` file under it, however deep, when the recorder is built with
*Fast DDS Pro*; the public *Fast DDS* cannot load directories.
The new ``-idl-include`` argument gives the directories where the files they include are searched for, in order.
Loading follows the rules of the *DDS Pipe* based tools: the first definition of a type wins, and a path or a type
that cannot be loaded is reported and the rest are still used.
Only a run where no data type at all could be loaded stops, as a file that did not parse used to.
See :ref:`user_manual_usage_idl_paths`.
