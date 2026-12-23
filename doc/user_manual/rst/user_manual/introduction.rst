.. include:: ../exports/alias.include

.. _user_manual_introduction:

############
Introduction
############

|eddsrecorder| turns the RTPS traffic of a DDS network into a :term:`SQLite` database you can query with plain SQL.
It works from a packet capture and never joins the DDS network, so you can test, analyze or log a distributed system
without adding a single DDS entity to it, and the recorded data keeps the real behavior and timing of the system.
:ref:`user_manual_use_cases` describes when that is worth the trade-offs.

************
How it works
************

|eddsrecorder| never subscribes to a topic.
It reads a packet capture (:term:`PCAP`) file produced by an external sniffer such as
`Wireshark <https://www.wireshark.org/>`_ and dissects the DDS wire protocol, :term:`RTPS`, found inside it.

A run goes through four stages:

#. **Packet extraction.**
   Every frame in the capture is examined, IPv4 fragments are reassembled, and the UDP payloads that begin with the
   ``RTPS`` magic word are handed to the protocol dissector.

#. **Entity discovery.**
   |eddsrecorder| decodes the :term:`SEDP` messages that DDS uses to announce its endpoints, and learns which
   :term:`DataWriter`\ s and :term:`DataReader`\ s exist, which :term:`Topic` each of them serves, and the name of the
   data type that topic carries.

#. **Type resolution.**
   The data types themselves come from the :term:`IDL` files and directories given with ``-idl``.
   |eddsrecorder| reads no type description from the wire, so without that file the samples are still recorded, but
   with no description of their types.

#. **Sample storage.**
   Every user sample is stored as the raw :term:`CDR` payload it traveled as.
   With ``-queryable`` and a known data type, it is also decoded into a row of a table for its topic.

.. _user_manual_introduction_what_you_get:

************
What you get
************

By default every sample is stored as the raw :term:`CDR` payload that was sent on the wire, in the schema that
*eProsima DDS Record & Replay* writes and the *eProsima DDS Monitor* reads, together with the topics and data types
found in the capture.
Nothing has to be decoded, so a topic is recorded even when no IDL file describes its data type:

.. code-block:: sql

    SELECT topic, type, COUNT(*) FROM Messages GROUP BY topic, type;

``-queryable`` keeps those tables and adds a table per DDS Topic whose columns are the members of its data type, so
the recorded values can be read with plain SQL:

.. code-block:: sql

    SELECT counter, message FROM Data_Example_HelloWorld_flat ORDER BY log_time;

It also adds tables for what only the capture can tell: the endpoints that were announced, the packets that
announced them, and the packet that carried each sample.
:ref:`user_manual_monitor_schema` and :ref:`user_manual_database_structure` describe the tables, and
:ref:`user_manual_querying_database` collects ready-to-use queries.

If you prefer a single file to a database, ``-mcap`` writes the same recording as an :term:`MCAP` file instead; see
:ref:`user_manual_mcap_output`.

.. note::

    This release needs an external sniffer to save the network traffic into a standard packet capture file.
    Future releases will include a built-in sniffer to process the network packets in real time.

*****************
Before you record
*****************

Two things decide whether a capture can be recorded at all, and both are settled before |eddsrecorder| runs.
First, the capture must contain the traffic you care about.
A sniffer running on an ordinary node only sees the traffic addressed to that node, so to observe a whole DDS network
you have to sniff a mirror port of the switch, also known as the :term:`switch debug port`.
Second, the capture must contain whole packets.
|eddsrecorder| discards truncated packets, so the sniffer has to be configured with an unlimited snapshot length.

:ref:`user_manual_capturing_traffic` explains how to get both right, and :ref:`user_manual_limitations` lists what
the current release can and cannot record.

****************
Where to go next
****************

* :ref:`user_manual_use_cases`: when non-intrusive recording is the right approach.
* :ref:`user_manual_capturing_traffic`: how to obtain a capture that |eddsrecorder| can process.
* :ref:`user_manual_usage`: the command line reference and a complete worked example.
* :ref:`user_manual_monitor_schema`: the tables every database recording has, compatible with
  *DDS Record & Replay*.
* :ref:`user_manual_database_structure`: the tables ``-queryable`` adds, one per DDS Topic.
* :ref:`user_manual_data_types`: how each IDL construct maps to SQL under ``-queryable``.
* :ref:`user_manual_mcap_output`: the ``-mcap`` output, an MCAP file instead of a database.
* :ref:`user_manual_querying_database`: SQL recipes to analyze a ``-queryable`` recording.
* :ref:`user_manual_limitations`: supported scenarios and troubleshooting.
