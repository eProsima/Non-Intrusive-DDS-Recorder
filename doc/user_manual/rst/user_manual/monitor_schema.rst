.. include:: ../exports/alias.include
.. include:: ../exports/roles.include

.. _user_manual_monitor_schema:

###############################
Default schema: Record & Replay
###############################

Every database |eddsrecorder| writes contains this schema, whatever the arguments, so the simplest command already
produces it:

.. code-block:: bash

    ni_ddsrecorder -db session.db capture.pcap

It is the schema *eProsima DDS Record & Replay* writes.
The tables, columns and keys match, with one addition, the ``Types.idl`` column described below, so a recording can
be opened with the *eProsima DDS Monitor* and replayed with ``ddsreplayer``.

``-queryable`` adds more tables beside these, one per DDS Topic with one column per data type member, plus a few
packet level tables.
:ref:`user_manual_database_structure` describes them.

.. _user_manual_monitor_schema_differences:

**********************
What this schema gives
**********************

All the samples go into a single ``Messages`` table, each one stored as the untouched :term:`CDR` payload.
That has three consequences:

* **No data type is required.**
  Nothing is deserialized, so a topic is recorded even when no :term:`IDL` file describes it.
  The per-topic tables of ``-queryable`` need the data type, and a topic without one gets no table there.

* **Any encapsulation is recorded.**
  The bytes are stored whatever their encapsulation, so a sample that the data type given with ``-idl`` cannot decode
  is still recorded here.

* **The recording can be replayed.**
  ``ddsreplayer`` publishes the stored payloads again, byte for byte.

What you give up is querying individual members with SQL, since the payload is an opaque blob until something decodes
it.
That is what ``-queryable`` adds.

.. note::

    This schema does not need ``-idl``, but uses it when given.
    The data types it declares fill in the ``idl``, ``information`` and ``object`` columns of ``Types``; the recorded
    payload is never affected.

.. _user_manual_monitor_schema_tables:

**********
The tables
**********

Without ``-queryable``, these six tables are the whole database.

.. list-table::
    :header-rows: 1
    :widths: 26 74

    *   - Table
        - Contents

    *   - ``Messages``
        - One row per recorded sample.

    *   - ``Topics``
        - One row per discovered DDS Topic.

    *   - ``Types``
        - One row per data type.

    *   - ``Partitions``
        - A single row holding the empty partition.

    *   - ``TopicsPartitions``
        - Associates each topic with that partition.

    *   - ``MessagesPartitions``
        - Associates each message with that partition.

Messages table
==============

.. list-table:: ``Messages`` table fields
    :header-rows: 1
    :widths: 24 16 60

    *   - Table field
        - Field type
        - Description

    *   - ``writer_guid``
        - ``TEXT``
        - :term:`Guid` of the publishing |br|
          DataWriter, as |br|
          ``<prefix>|<entity>``. The prefix is |br|
          twelve zero padded hexadecimal |br|
          bytes; the entity id is four |br|
          hexadecimal bytes that are not zero |br|
          padded. Together with |br|
          ``sequence_number`` it is the |br|
          primary key.

    *   - ``sequence_number``
        - ``INTEGER``
        - RTPS sequence number the writer |br|
          assigned to the sample.

    *   - ``data_json``
        - ``TEXT``
        - Always empty, since |eddsrecorder| |br|
          never deserializes the sample here.

    *   - ``data_cdr``
        - ``BLOB``
        - The serialized sample exactly as it |br|
          was sent, including its four byte |br|
          encapsulation header.

    *   - ``data_cdr_size``
        - ``INTEGER``
        - Size of ``data_cdr`` in bytes, header |br|
          included.

    *   - ``topic`` |br|
          ``type``
        - ``TEXT``
        - Name of the DDS Topic and of its data |br|
          type, recovered from the discovery |br|
          traffic.

    *   - ``key``
        - ``TEXT``
        - Always empty: the instance key would |br|
          require decoding the sample.

    *   - ``log_time``
        - ``DATETIME``
        - When the sniffer captured the packet, |br|
          as ``YYYY-MM-DD HH:MM:SS.nnnnnnnnn`` |br|
          in UTC.

    *   - ``publish_time``
        - ``DATETIME``
        - When the publishing participant sent |br|
          the sample, taken from the RTPS |br|
          source timestamp, in the same format.

.. important::

    ``(writer_guid, sequence_number)`` is the primary key, so duplicates are removed on insertion.
    A sample that appears several times in the capture, because it was seen both as multicast and as unicast or
    because the writer repaired it, is stored once.
    A row count is therefore a count of distinct samples.
    To count transmissions, use the ``MessagesCapture`` table that ``-queryable`` adds; see
    :ref:`user_manual_querying_database_samples`.

Topics and Types tables
=======================

.. list-table::
    :header-rows: 1
    :widths: 30 70

    *   - Table field
        - Description

    *   - ``Topics.name`` |br|
          ``Topics.type``
        - Name of the DDS Topic and of its data type, as announced. |br|
          The topic name is stored verbatim and never used as an |br|
          SQL identifier, so none of the character substitutions |br|
          described in :ref:`user_manual_database_structure_table_names` |br|
          apply.

    *   - ``Topics.qos``
        - The QoS of the topic, in the YAML format *DDS Record & Replay* |br|
          uses: ``reliability``, ``durability`` and ``ownership`` as |br|
          announced in the discovery traffic, and ``keyed``. |br|
          See :ref:`user_manual_limitations_entities` for what each |br|
          one can and cannot express.

    *   - ``Types.name``
        - Name of the data type.

    *   - ``Types.idl``
        - The data type rendered as IDL, from the file given with |br|
          ``-idl``. Empty when that file does not declare it, or |br|
          when no file was given. |br|
          Nothing in the tool reads it back. |br|
          **This column does not exist in a recording made by** |br|
          **DDS Record & Replay**; see the note below.

    *   - ``Types.information`` |br|
          ``Types.object``
        - The complete ``TypeIdentifier`` and ``TypeObject`` of the |br|
          data type, each the base64 of its CDR, which is what the |br|
          *DDS Monitor* and ``ddsreplayer`` decode. |br|
          The RTPS traffic carries neither: both are generated from |br|
          the data type declared in the file given with ``-idl``, |br|
          so both are empty when that file did not declare it. |br|
          A type built from other types also gets one row per type |br|
          it needs; see the note below.

    *   - ``is_ros2_topic`` |br|
          ``is_ros2_type``
        - Always ``false``.

.. note::

    ``Types.idl`` is the one place where this schema departs from the one *DDS Record & Replay* writes.
    The two type columns of that schema hold base64 of a serialized ``TypeIdentifier`` or ``TypeObject``, so the IDL
    text, which is what a person reading the recording wants to see, gets a column of its own.
    Other tools are not affected: a reader that selects the original columns by name never sees it, and the column has
    a default so that a writer unaware of it can still insert a type.

.. note::

    A ``TypeObject`` refers to the types of its members by their ``TypeIdentifier`` instead of describing them, so a
    data type built from other types cannot be rebuilt from its own row alone.
    Each type it is built from therefore gets its own row, named ``__dep__/`` followed by its ``TypeIdentifier``,
    which is how *DDS Record & Replay* names them.
    No ``Topics`` row ever names one of those rows, and a tool looking up the data type of a topic skips them.

.. _user_manual_monitor_schema_querying:

********
Querying
********

The recording is an ordinary SQLite file, and listing what was captured needs no type information:

.. code-block:: sql

    SELECT t.name, t.type, COUNT(m.sequence_number) AS samples
    FROM Topics t LEFT JOIN Messages m ON m.topic = t.name AND m.type = t.type
    GROUP BY t.name, t.type
    ORDER BY samples DESC;

SQL cannot see inside the payload, but it can see its size, which is often enough to characterize the traffic:

.. code-block:: sql

    SELECT topic, COUNT(*) AS samples, MIN(data_cdr_size) AS min_bytes,
           MAX(data_cdr_size) AS max_bytes, SUM(data_cdr_size) AS total_bytes
    FROM Messages GROUP BY topic;

To read the values inside a sample, record with ``-queryable``, open the database with the *DDS Monitor*, or decode
``data_cdr`` with the type support generated from the corresponding IDL.
