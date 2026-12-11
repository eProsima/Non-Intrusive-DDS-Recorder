.. include:: ../exports/alias.include
.. include:: ../exports/roles.include

.. _user_manual_database_structure:

################
Queryable schema
################

The *DDS Record & Replay* tables described in :ref:`user_manual_monitor_schema` are written whatever the arguments.
``-queryable`` adds more tables beside them, so a recording made with it is still a valid *DDS Record & Replay*
database and can still be replayed.

It adds two kinds of table:

* One table per DDS Topic, whose columns are the members of the topic data type, so the samples can be read with
  ordinary SQL without decoding a :term:`CDR` blob.
  This is where the name comes from.
  It needs the data type of the topic, from the file passed with ``-idl``; a topic whose type is unknown gets no
  table, and its samples stay in ``Messages`` as :term:`CDR`, as they would without ``-queryable``.

* The packet level tables, holding what the capture shows and the *DDS Record & Replay* schema has no column for:
  the endpoints that were announced, which packet carried which sample, and between which addresses.

.. _user_manual_database_structure_discovery_tables:

*******************
Packet level tables
*******************

Endpoints
=========

One row per DDS :term:`DataWriter` or :term:`DataReader` announced in the discovery traffic.

.. list-table::
    :header-rows: 1
    :widths: 24 16 60

    *   - Column
        - Type
        - Description

    *   - ``guid``
        - TEXT
        - :term:`Guid` of the endpoint, spelled exactly as |br|
          ``Messages.writer_guid`` spells a writer. |br|
          Primary key.

    *   - ``kind``
        - TEXT
        - ``DataWriter`` or ``DataReader``.

    *   - ``topic``
        - TEXT
        - Name of the DDS Topic the endpoint serves.

    *   - ``type``
        - TEXT
        - Name of the DDS Topic data type.

Because ``guid`` uses the same spelling as ``Messages.writer_guid``, the two join without any conversion:

.. code-block:: sql

    SELECT e.kind, e.topic, COUNT(m.sequence_number)
        FROM Endpoints e LEFT JOIN Messages m ON m.writer_guid = e.guid
        GROUP BY e.guid;

DiscoveryMessages
=================

One row per discovery packet in the capture.
An endpoint announced repeatedly, or to several destinations, has several rows.

.. list-table::
    :header-rows: 1
    :widths: 24 16 60

    *   - Column
        - Type
        - Description

    *   - ``packet_id``
        - INTEGER
        - Ordinal of the packet inside the capture |br|
          file. Not unique: one packet carries |br|
          several RTPS submessages, so it can |br|
          appear on more than one row.

    *   - ``log_time``
        - DATETIME
        - When the sniffer saw the packet.

    *   - ``publish_time``
        - DATETIME
        - Source timestamp carried by the packet.

    *   - ``ip_src``
        - TEXT
        - Source IPv4 address.

    *   - ``ip_dst``
        - TEXT
        - Destination IPv4 address.

    *   - ``dst_guid_prefix``
        - TEXT
        - GuidPrefix the packet was addressed to, |br|
          or ``NULL`` when it carried no |br|
          ``INFO_DST`` and so was addressed to |br|
          every participant.

    *   - ``endpoint_guid``
        - TEXT
        - The endpoint announced, referencing |br|
          ``Endpoints.guid``.

    *   - ``kind``
        - TEXT
        - ``DataWriter`` or ``DataReader``.

The announcing participant is the one that owns the endpoint, so its GuidPrefix is the prefix half of
``endpoint_guid`` and has no column of its own.

MessagesCapture
===============

One row per transmission of a user sample.
A packet that carried several samples gives one row for each, all with the same ``packet_id``.

.. list-table::
    :header-rows: 1
    :widths: 24 16 60

    *   - Column
        - Type
        - Description

    *   - ``packet_id``
        - INTEGER
        - Ordinal of the packet inside the capture |br|
          file. Not unique: one packet carries |br|
          several RTPS submessages, so it can |br|
          appear on more than one row.

    *   - ``writer_guid``
        - TEXT
        - Together with ``sequence_number``, |br|
          references ``Messages``.

    *   - ``sequence_number``
        - INTEGER
        - Sequence number of the sample.

    *   - ``log_time``
        - DATETIME
        - When the sniffer saw the packet.

    *   - ``ip_src``
        - TEXT
        - Source IPv4 address.

    *   - ``ip_dst``
        - TEXT
        - Destination IPv4 address.

    *   - ``dst_guid_prefix``
        - TEXT
        - GuidPrefix the packet was addressed to, |br|
          or ``NULL``.

``Messages`` is keyed on ``(writer_guid, sequence_number)``, so a sample that traveled twice, because it was sent
both as multicast and as unicast or because the writer repaired it, appears once there.
Here each transmission is a row of its own:

.. code-block:: sql

    SELECT writer_guid, sequence_number, COUNT(*) FROM MessagesCapture
        GROUP BY 1, 2 HAVING COUNT(*) > 1;

DataTables
==========

Names the per-topic tables.

.. list-table::
    :header-rows: 1
    :widths: 24 16 60

    *   - Column
        - Type
        - Description

    *   - ``topic``
        - TEXT
        - Name of the DDS Topic.

    *   - ``type``
        - TEXT
        - Name of the DDS Topic data type.

    *   - ``member_path``
        - TEXT
        - Empty for the topic's own table, |br|
          otherwise the collection member the |br|
          table holds.

    *   - ``table_name``
        - TEXT
        - The SQL name of the table.

.. _user_manual_database_structure_user_topics_tables:

******************
User Topics tables
******************

.. _user_manual_database_structure_table_names:

Table names
===========

A DDS topic name may contain characters that are not valid in an unquoted SQL identifier, so to keep table names
easy to type, the table of a topic is named ``Data_`` followed by the topic name with every character outside
``A-Z``, ``a-z``, ``0-9`` and ``_`` replaced by an underscore.
For example, the topic ``Example HelloWorld`` is stored in a table named ``Data_Example_HelloWorld``.

Two different topic names can end up with the same identifier that way.
When that happens, |eddsrecorder| gives the second one a numeric suffix, and records every table in ``DataTables``:

.. code-block:: sql

    SELECT table_name FROM DataTables WHERE topic = 'Example HelloWorld' AND member_path = '';

Read the name from there instead of reproducing the substitution by hand, which goes wrong as soon as a suffix has
been added.

Topic main tables
=================

The main table of a topic holds one row per sample: two key columns, then one column per member of the data type.

.. list-table::
    :header-rows: 1
    :widths: 24 16 60

    *   - Column
        - Type
        - Description

    *   - ``writer_guid``
        - TEXT
        - Together with ``sequence_number``, the |br|
          primary key, referencing ``Messages``.

    *   - ``sequence_number``
        - INTEGER
        - Sequence number of the sample.

    *   - *one per member*
        - *depends*
        - The members of the data type, |br|
          flattened as described below.

Everything else about a sample, from the timestamps to the topic name, stays in ``Messages`` and is not repeated in
every topic table.
Reading a sample with those columns is therefore a join, and the ``_flat`` view created next to each table does it
for you:

.. code-block:: sql

    SELECT log_time, counter, message FROM Data_Example_HelloWorld_flat ORDER BY log_time;

A nested structure is flattened into the same table, its member names prefixed with the path that reaches them, so a
member ``ins`` of type ``Inside`` with a member ``count`` becomes the column ``ins_count``.
Member names are emitted as quoted identifiers, so a member named after an SQLite keyword needs no renaming.

A union adds a ``<path>_discriminator`` column holding the value that selected the branch, and one column per branch.
The columns of the branches a sample did not take are ``NULL``.

Topic auxiliary tables
======================

An array or a sequence member cannot fit in one column, so it gets a table of its own, named after the main table and
the member: ``Data_Example_Arrays_ocarray`` for the member ``ocarray``.
It holds one row per element.

.. list-table::
    :header-rows: 1
    :widths: 24 16 60

    *   - Column
        - Type
        - Description

    *   - ``writer_guid``
        - TEXT
        - Together with ``sequence_number``, |br|
          identifies the sample the element |br|
          belongs to.

    *   - ``sequence_number``
        - INTEGER
        - Sequence number of the sample.

    *   - ``index_0`` ... ``index_n``
        - INTEGER
        - Position of the element. One column per |br|
          array dimension; a sequence has one.

    *   - ``value``
        - *depends*
        - The element, when it is a simple type.

    *   - *one per member*
        - *depends*
        - When the element is a structure, its |br|
          members are flattened here instead of |br|
          a single ``value`` column.

The key columns are the same as the main table's, so an element joins back to its sample, and through it to
``Messages``:

.. code-block:: sql

    SELECT m.log_time, a.index_0, a.value
        FROM Data_Example_Arrays_ocarray a
        JOIN Messages m USING (writer_guid, sequence_number)
        ORDER BY m.log_time, a.index_0;

*******************
Unsupported members
*******************

If a single member has a type with no column representation, the whole topic gets no table.
That covers maps, bitsets, bitmasks, 128 bit floats, wide strings, and a collection nested inside another collection.
The samples are still recorded as :term:`CDR` in ``Messages``, and the reason is printed on the console.
