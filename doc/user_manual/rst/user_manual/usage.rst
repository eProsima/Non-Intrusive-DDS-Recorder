.. include:: ../exports/alias.include
.. include:: ../exports/roles.include

.. _user_manual_usage:

#####
Usage
#####

|eddsrecorder| is a command line application that reads a capture file and writes a :term:`SQLite` database, or an
:term:`MCAP` file:

.. code-block:: bash

    ni_ddsrecorder <pcapFile> [-db <database>] [-mcap <file>] [-idl <path>]... [-idl-include <directory>]...
                   [-queryable] [-version] [-help]

.. _user_manual_usage_application_arguments:

***********************
Command line parameters
***********************

.. list-table::
    :header-rows: 1
    :widths: 18 12 12 12 46

    *   - Command
        - Option
        - Value
        - Default
        - Description

    *   - Capture File
        - ``<pcapFile>``
        - String
        -
        - Path of the capture file to analyze, in |br|
          :term:`PCAP` format. |br|
          The argument has no flag: any token that |br|
          is not recognized as an option is taken |br|
          as the capture file name.

    *   - Database
        - ``-db``
        - String
        - ``dump.db``
        - Path of the SQLite file that will hold |br|
          the translated RTPS messages.

    *   - IDL Path
        - ``-idl``
        - String
        -
        - IDL file describing the data types used |br|
          in the captured system, or a directory |br|
          whose ``.idl`` files are all loaded, |br|
          however deep (*Fast DDS Pro* only). |br|
          Repeat it to give several paths. |br|
          It is the only source of data types: |br|
          the RTPS traffic carries no type |br|
          description |eddsrecorder| reads. |br|
          Without it a capture is still recorded, |br|
          it just carries no type description |br|
          and gets no per-topic table. |br|
          See |br|
          :ref:`user_manual_usage_idl_naming_policy`.

    *   - IDL Include Path
        - ``-idl-include``
        - String
        -
        - Directory where the files included by |br|
          the IDL files are searched for. |br|
          Repeat it to give several directories, |br|
          which are searched in that order. |br|
          It requires at least one ``-idl``.

    *   - Queryable schema
        - ``-queryable``
        -
        -
        - Also store each sample in a table of |br|
          its own DDS Topic, with one column |br|
          per data type member. |br|
          The *DDS Record & Replay* tables |br|
          are still written, so a recording |br|
          made with it can still be replayed. |br|
          Needs ``-idl`` to know the data types. |br|
          See |br|
          :ref:`user_manual_database_structure`.

    *   - MCAP output
        - ``-mcap``
        - String
        -
        - Write the recording as an :term:`MCAP` |br|
          file with this name instead of a |br|
          database. Mutually exclusive with |br|
          ``-db``. Each sample is stored as its |br|
          raw CDR payload, so no data type is |br|
          needed. |br|
          See :ref:`user_manual_mcap_output`.

    *   - Version
        - ``-version``
        -
        -
        - Print the version and exit, |br|
          as ``ni_ddsrecorder version X.Y.Z``.

    *   - Help
        - ``-help``
        -
        -
        - Print the usage information and exit.

.. note::

    A database recording always contains the tables of the *DDS Record & Replay* schema, whatever the arguments.
    They store every sample as its raw :term:`CDR` payload and need no data type, which is why a capture is recorded
    in full even when no IDL file describes it.
    ``-queryable`` adds tables beside them: one per DDS Topic with one column per data type member, and the packet
    level tables that hold what only the capture can tell.
    :ref:`user_manual_monitor_schema` describes the first set, and :ref:`user_manual_database_structure` describes
    what ``-queryable`` adds.

.. warning::

    ``-db`` and ``-mcap`` both name the output, so they cannot be combined.
    If you pass both, the command is refused before anything is written.

.. warning::

    |eddsrecorder| does not append to an existing database.
    When the file passed with ``-db`` already contains tables written by a previous run, those tables are dropped or
    emptied before the new capture is processed.
    Use a different file name for each capture you want to keep.

.. _user_manual_usage_example:

****************
Example of usage
****************

This section walks through the example distributed with the application, located at:

.. code-block:: text

    [Recorder Install dir]/examples/HelloWorld

The folder contains the IDL file describing the data type, a PCAP file with the sniffed traffic of a simple DDS
publisher and subscriber, and the SQLite databases that result from processing it with and without ``-queryable``.
The data type is:

.. code-block:: idl

    struct HelloWorld {
        long counter;
        string message;
    };

The publisher writes the samples on a topic named ``Example HelloWorld``.

Generating the applications and sniffing some network packets
=============================================================

Most DDS implementations provide an IDL compiler that generates the type support for a user data type together with an
example publisher-subscriber application.
In the case of |efastdds|, that tool is ``Fast DDS-Gen``.
Use it to generate a simple publisher/subscriber pair, run it, and record the traffic with a network sniffer as
described in :ref:`user_manual_capturing_traffic`.

.. note::

    You can skip this step and use the PCAP file that ships with the application.

Generating the SQLite database
==============================

Run |eddsrecorder| on the capture to produce the database, from a directory where you can create files:

.. code-block:: bash

    ni_ddsrecorder -db HelloWorld.db HelloWorld.pcap

The application reports its progress and the number of RTPS packets it recognized:

.. code-block:: text

    Processing file...
    Number of processed RTPS packets: 147

A count of zero means that no RTPS traffic was found in the capture.
:ref:`user_manual_limitations_troubleshooting` lists the usual causes.

.. _user_manual_usage_exit_status:

Exit status
===========

|eddsrecorder| reports the outcome of a run through its exit status, so it can be tested from a script:

.. list-table::
    :header-rows: 1
    :widths: 12 88

    *   - Status
        - Meaning

    *   - ``0``
        - The capture was processed, or ``-help`` or ``-version`` was printed. |br|
          A capture holding no RTPS traffic also counts as success: it is a valid |br|
          input, and the recording it produces is empty.

    *   - ``1``
        - The command line was understood but the work could not be carried out, |br|
          for instance because the capture file could not be opened or no data type |br|
          could be loaded from the paths given with ``-idl``.

    *   - ``2``
        - The command line was not understood: no capture file was named, an |br|
          option was given without its value, or ``-idl-include`` was given |br|
          without any ``-idl``.

A run that ends with status ``0`` may therefore have recorded nothing.
The number of packets recognized, printed on the console, tells you:

.. code-block:: text

    Number of processed RTPS packets: 0

:ref:`user_manual_limitations_troubleshooting` lists the usual causes.

Understanding the SQLite database
=================================

The recording above used no ``-idl`` file, so it holds the samples but no description of their data type.
Record it again with the IDL that ships beside the capture to get both:

.. code-block:: bash

    ni_ddsrecorder -db HelloWorld.db -idl HelloWorld.idl HelloWorld.pcap

Either way, the database contains the six tables of the *DDS Record & Replay* schema:

.. code-block:: text

    Messages  MessagesPartitions  Partitions  Topics  TopicsPartitions  Types

:ref:`user_manual_monitor_schema` describes each of them.
Any SQLite browser can open the database, and every result shown here was obtained with the ``sqlite3`` command line
client.

Topics and Types
----------------

``Topics`` holds the DDS Topic and the name of its data type, and ``Types`` holds the type itself, rendered as IDL
from the file given with ``-idl``:

.. code-block:: sql

    SELECT name, type FROM Topics;
    SELECT idl FROM Types;

.. code-block:: text

    Example HelloWorld|HelloWorld

    @extensibility(APPENDABLE)
    struct HelloWorld
    {
        long counter;
        string message;
    };

Without ``-idl`` the ``Types`` row is still written, with an empty ``idl`` column.

The ``information`` and ``object`` columns hold the XTypes ``TypeIdentifier`` and ``TypeObject`` of the same data
type, each as the base64 of its CDR.
The RTPS traffic carries neither: |eddsrecorder| generates them from the type declared in the file given with
``-idl``, so they are empty whenever the ``idl`` column is.
A data type built from other types also gets a row for each type it is built from, named with a ``__dep__/`` prefix,
so that a reader can rebuild it from the database alone.

Messages
--------

``Messages`` holds one row per sample, keyed on the writer and the sequence number, with the payload kept as the raw
:term:`CDR` it traveled as:

.. code-block:: sql

    SELECT sequence_number, log_time, data_cdr_size FROM Messages ORDER BY sequence_number LIMIT 3;

.. code-block:: text

    1|2013-06-18 13:08:52.160848000|28
    2|2013-06-18 13:08:56.162000000|28
    3|2013-06-18 13:09:00.163239000|28

``log_time`` is when the sniffer saw the packet and ``publish_time`` is the source timestamp the writer put in it.

Adding the queryable tables
===========================

``-queryable`` keeps everything above and adds to it:

.. code-block:: bash

    ni_ddsrecorder -db HelloWorld-queryable.db -queryable -idl HelloWorld.idl HelloWorld.pcap

Four more tables appear, plus one table and one view for the topic itself:

.. code-block:: text

    DataTables  DiscoveryMessages  Endpoints  MessagesCapture
    Data_Example_HelloWorld  Data_Example_HelloWorld_flat

Endpoints and DiscoveryMessages
-------------------------------

|eddsrecorder| finds two endpoint discovery messages, one from the publisher and one from the subscriber application.
``Endpoints`` holds the endpoints they announced, and ``DiscoveryMessages`` holds the packets that announced them:

.. code-block:: sql

    SELECT guid, kind FROM Endpoints;
    SELECT packet_id, ip_src, ip_dst, kind FROM DiscoveryMessages;

.. code-block:: text

    c0.a8.01.0c.00.00.19.04.00.00.00.01|80.0.0.3|DataWriter
    c0.a8.44.05.00.00.15.98.00.00.00.01|80.0.0.4|DataReader

    23|192.168.1.12|239.255.0.1|DataWriter
    29|192.168.1.26|192.168.1.12|DataReader

``Endpoints.guid`` is spelled exactly as ``Messages.writer_guid``, so the two join without conversion.

MessagesCapture
---------------

``Messages`` describes the recording as a DDS application would see it, so it says nothing about which packet carried
a sample or between which addresses.
``MessagesCapture`` holds that, one row each time a sample traveled, so a packet carrying several samples gives several
rows:

.. code-block:: sql

    SELECT COUNT(*) FROM Messages;
    SELECT COUNT(*) FROM MessagesCapture;

.. code-block:: text

    30
    31

The counts differ because one sample traveled twice.
``Messages`` is keyed on ``(writer_guid, sequence_number)`` and holds it once, while ``MessagesCapture`` keeps both
transmissions:

.. code-block:: sql

    SELECT writer_guid, sequence_number, COUNT(*) FROM MessagesCapture
        GROUP BY 1, 2 HAVING COUNT(*) > 1;

.. code-block:: text

    c0.a8.01.0c.00.00.19.04.00.00.00.01|80.0.0.3|1|2

The topic table
---------------

``Data_Example_HelloWorld`` holds the deserialized samples, one column per member of the data type:

.. code-block:: text

    writer_guid  sequence_number  counter  message

The first two columns are the key back into ``Messages``; ``counter`` and ``message`` are the fields of the
``HelloWorld`` data type.
The table is named ``Data_Example_HelloWorld`` while the topic is named ``Example HelloWorld``, because the space is
replaced by an underscore to keep table names readable.
``DataTables`` records the mapping, so you never have to reproduce that substitution by hand:

.. code-block:: sql

    SELECT topic, member_path, table_name FROM DataTables;

.. code-block:: text

    Example HelloWorld||Data_Example_HelloWorld

The timestamps of a sample are in ``Messages``, so reading them next to the values takes a join.
The ``_flat`` view does that join for you and reads like a single table:

.. code-block:: sql

    SELECT log_time, counter, message FROM Data_Example_HelloWorld_flat ORDER BY log_time LIMIT 4;

.. code-block:: text

    2013-06-18 13:08:52.160848000|0|HelloWorld 0
    2013-06-18 13:08:56.162000000|1|HelloWorld 1
    2013-06-18 13:09:00.163239000|2|HelloWorld 2
    2013-06-18 13:09:04.164486000|3|HelloWorld 3

:ref:`user_manual_querying_database` has more queries.

.. _user_manual_usage_idl_naming_policy:

********************************
A note on IDL file naming policy
********************************

|eddsrecorder| reads no data type description from the RTPS traffic, so the IDL files given with ``-idl`` are the only
way to describe the types of a captured system.
Without them the capture is still recorded in full, as :term:`CDR`, but ``Types.idl`` stays empty and ``-queryable``
produces no topic table.
Two rules apply to those file.

First, the type name must match the one announced on the wire.
|eddsrecorder| looks the type up by the ``dataType`` name found in the discovery messages.
For example, if a topic is named ``SimpleDataTopic`` and its type is ``SimpleDataType``, the structure defining it in
the IDL must be named ``SimpleDataType``.

Second, the files must declare every type you want described.
They are parsed once, as a whole, and every structure, union, enumeration and alias in it them kept.
A topic whose type is not among them is recorded without a description, which is not an error.

Member names are emitted as quoted SQL identifiers, so a member named after an SQLite keyword, such as ``index`` or
``order``, needs no renaming.

.. _user_manual_usage_idl_paths:

Several IDL files and directories
=================================

``-idl`` may be given more than once, and each value may be a file or a directory.
A directory loads every file with the ``.idl`` extension under it, however deep, in path order.
The files they include are searched in the directories given with ``-idl-include``, in the order they were given;
the files under a directory passed to ``-idl`` also find the includes that sit in that directory.

.. important::

    **Loading a directory requires Fast DDS Pro.**
    The IDL files are parsed by the |fastdds| library |eddsrecorder| is built with, and only *Fast DDS Pro* can take a
    directory as a path.
    The public |fastdds| takes every path as a single IDL file, so a directory is reported as an error and none of its
    types is loaded, while the IDL files given one by one still load.
    When a directory is the only ``-idl`` given, no data type is loaded at all and the run stops with exit status ``1``.
    With the public |fastdds|, give every IDL file with its own ``-idl``.

.. code-block:: bash

    ni_ddsrecorder -db capture.db \
        -idl types/HelloWorld.idl -idl more_types \
        -idl-include common_idl \
        capture.pcap

Loading follows the same rules as the *DDS Pipe* based tools, such as *Fast DDS Spy* and
*DDS Record & Replay*:

* The paths are loaded in the order they were given, and a type declared more than once keeps its first definition.
  A different definition of it found later is reported and left out.
* Loading is best effort: a path that does not exist, a file that does not parse or a type that cannot be built is
  reported as an ``ERROR`` line, and every type that could be loaded is still used.
* If no data type at all can be loaded, |eddsrecorder| prints ``Error parsing the IDL files`` and stops without
  processing the capture, with exit status ``1``.

.. note::

    The *DDS Pipe* based tools also offer an IDL ``priority`` option, which decides whether a type loaded from IDL
    replaces the one discovered from the network.
    |eddsrecorder| reads no type from the network, so the IDL types are always the ones used and there is no such
    option.
