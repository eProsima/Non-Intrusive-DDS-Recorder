.. include:: ../exports/alias.include
.. include:: ../exports/roles.include

.. _user_manual_limitations:

###############################
Limitations and troubleshooting
###############################

|eddsrecorder| rebuilds a DDS session from the bytes that were sent on the wire.
Anything that never reached the capture point, or that the dissector does not decode, is missing from the recording.
This section lists what the current release records, and maps the symptoms of an incomplete recording to their
causes.

.. _user_manual_limitations_scope:

****************
What is recorded
****************

Network layers
==============

.. list-table::
    :header-rows: 1
    :widths: 24 38 38

    *   - Layer
        - Recorded
        - Not recorded

    *   - Link
        - Ethernet II (``EN10MB``), |br|
          loopback (``NULL`` and |br|
          ``LOOP``), Linux cooked |br|
          capture (``LINUX_SLL`` and |br|
          ``LINUX_SLL2``), used by the |br|
          ``any`` interface, and raw IP |br|
          (``RAW``). |br|
          See |br|
          :ref:`user_manual_limitations_link_layers`.
        - Any other link layer, |br|
          including VLAN tagged |br|
          frames. |br|
          The link layer is reported |br|
          when the file is opened, so |br|
          an unsupported capture is |br|
          not silently empty.

    *   - Network
        - IPv4, including fragmented |br|
          datagrams, which are |br|
          reassembled.
        - IPv6.

    *   - Transport
        - UDP.
        - TCP, and the RTPS/TCP |br|
          transport built on it. |br|
          Shared memory transports |br|
          never reach the network.

    *   - RTPS
        - The ``INFO_TS``, ``INFO_DST`` |br|
          and ``DATA`` submessages.
        - ``DATA_FRAG``, and therefore |br|
          any sample large enough to |br|
          be fragmented by RTPS. |br|
          ``HEARTBEAT``, ``ACKNACK`` |br|
          and ``GAP`` are ignored, so |br|
          the reliability protocol is |br|
          not reconstructed.

.. _user_manual_limitations_link_layers:

Supported link layers
=====================

|eddsrecorder| reads the link layer of the capture file and locates the IPv4 datagram accordingly, so a capture taken
on a loopback interface or on the Linux ``any`` pseudo-interface is processed the same way as one taken on an Ethernet
interface.

.. list-table::
    :header-rows: 1
    :widths: 26 22 52

    *   - Link layer
        - pcap name
        - Where it comes from

    *   - Ethernet II
        - ``EN10MB``
        - Any Ethernet or Wi-Fi interface, and the Linux |br|
          loopback interface ``lo``, which uses a synthetic |br|
          Ethernet header.

    *   - BSD loopback
        - ``NULL``
        - Loopback interfaces on macOS and the BSDs, and |br|
          loopback capture on Windows.

    *   - OpenBSD loopback
        - ``LOOP``
        - Loopback interfaces on OpenBSD.

    *   - Linux cooked capture v1
        - ``LINUX_SLL``
        - The Linux ``any`` pseudo-interface, which captures |br|
          on every interface at once.

    *   - Linux cooked capture v2
        - ``LINUX_SLL2``
        - The Linux ``any`` pseudo-interface with recent |br|
          versions of *Wireshark* and ``tcpdump``.

    *   - Raw IP
        - ``RAW``
        - Tunnel interfaces, and captures produced by tools |br|
          that store the IP datagram with no link header.

Only IPv4 is extracted from these link layers.
A capture whose link layer is not in this list is reported when the file is opened, naming the link layer that was
found, and no packet is processed.

.. _user_manual_limitations_entities:

DDS entities
============

|eddsrecorder| tracks DDS entities at the endpoint level.
The :term:`SEDP` announcements of DataWriters and DataReaders are decoded and stored, while the :term:`SPDP`
participant announcements are skipped: a participant is only visible through the :term:`GuidPrefix` of its endpoints.

Of the QoS policies an announcement carries, three are recorded in the ``qos`` column of ``Topics``: reliability,
durability and ownership.
They are what the *DDS Record & Replay* schema has room for, and on replay they are applied as the discovered QoS of
the topic.
Everything else an announcement holds, from deadline to lifespan to partitions, is dropped.
``durability`` is a boolean, so it cannot tell ``TRANSIENT`` and ``PERSISTENT`` apart from ``TRANSIENT_LOCAL``.
The :term:`MCAP` output records none of them; its channels carry the *DDS Record & Replay* defaults.

The fourth value in that column, ``keyed``, is not a QoS policy.
It is read from the ``entityKind`` octet of the endpoint's :term:`Guid`, which RTPS uses to say whether the endpoint
was created on a keyed topic, so it is available even without an ``-idl`` file.
When that octet names no known endpoint kind, the data type from ``-idl`` decides, and without that file the topic is
recorded as unkeyed.

.. note::

    Both the DataWriters and the DataReaders of a topic announce it, and they may not agree.
    The QoS of a DataWriter wins, because replaying a topic publishes it.

Data types
==========

|eddsrecorder| reads no data type description from the wire.
The types come from the file given with the ``-idl`` argument, described in
:ref:`user_manual_usage_idl_naming_policy`; without it a capture is recorded in full but carries no type description
and gets no per-topic table.

:ref:`user_manual_data_types` describes how IDL constructs map to SQL.
In short, the per-topic tables of ``-queryable`` cannot hold:

* The ``long double`` and ``wstring`` types, maps, bitsets and bitmasks.
* A collection whose elements are collections, or structures that contain a collection.

A topic whose data type uses any of these gets no table.

.. note::

    These limits only affect the per-topic tables of ``-queryable``.
    ``Messages`` and the ``-mcap`` output store each sample as a raw :term:`CDR` payload, so they need no data type and
    record these topics like any other; they just do not give per-member SQL access to the values.
    See :ref:`user_manual_monitor_schema` and :ref:`user_manual_mcap_output`.

Security
========

The dissector reads the RTPS submessages directly from the capture.
Traffic protected with DDS Security is encrypted on the wire and cannot be decoded.

.. _user_manual_limitations_troubleshooting:

***************
Troubleshooting
***************

The database is empty and no RTPS packets were found
====================================================

|eddsrecorder| prints ``Number of processed RTPS packets: 0``.

* The capture contains no RTPS traffic at all.
  Confirm it with the ``rtps`` display filter in Wireshark, as described in
  :ref:`user_manual_capturing_traffic_checking`.
* **The link layer of the capture is not supported.**
  |eddsrecorder| reports this when it opens the file:

  .. code-block:: text

      ERROR<pcapReader::checkLinkType>: Unsupported link layer IEEE802_11 (105) in file capture.pcap.
      Supported link layers are EN10MB (Ethernet), NULL and LOOP (loopback), LINUX_SLL and LINUX_SLL2
      (Linux cooked capture, used by the 'any' interface) and RAW (raw IP)

  The link layer cannot be converted afterwards, so the capture has to be taken again on an interface with a
  supported link layer, or on the Linux ``any`` pseudo-interface.
  See :ref:`user_manual_limitations_link_layers`.

  .. warning::

      ``editcap -T`` only changes the declared encapsulation and leaves the frames as they were.
      A file converted that way is accepted but contains no recognizable traffic.
* **The capture is a** ``pcapng`` **file and the Windows runtime is WinPcap.**
  *WinPcap* embeds libpcap 1.0, which predates the format, so the file cannot be opened and no packet is processed.
  Install *Npcap* instead, or convert the file with ``editcap -F pcap``.
  See :ref:`user_manual_capturing_traffic_formats`.
* The traffic uses a transport that is not dissected, such as RTPS over TCP or over IPv6.
* The capture was taken on an interface that does not see the DDS traffic.
  See :ref:`user_manual_capturing_traffic_where`.

Far fewer packets than expected, with capture length errors
===========================================================

The console shows repeated errors of the form:

.. code-block:: text

    ERROR<pcapReader::processPacket>: Packet with different capture length than off wire length

The capture was taken with a limited snapshot length and its packets are truncated.
|eddsrecorder| discards each truncated packet, so a recording made from such a capture usually has a few topics and
endpoints and few or no samples.
Take the capture again with an unlimited snapshot length, as described in :ref:`user_manual_capturing_traffic`.
A truncated capture cannot be repaired.

The discovery tables are populated but a topic has no table
===========================================================

The topic appears in ``Topics`` and ``Endpoints``, yet ``DataTables`` names no table for it.

* No IDL file was given, or it does not declare the type.
  |eddsrecorder| reads no type description from the wire, so ``-idl`` is the only source.
  The console says which of the two it was.
* The data type uses an unsupported construct.
  The console names the member that caused it.
  See :ref:`user_manual_data_types_unsupported`.
* No sample was captured.
  Discovery is largely multicast while user samples are often unicast, so a capture point may see the announcements
  of a topic without seeing its data.

The topic table exists but some samples are missing
===================================================

* Samples large enough to be fragmented by RTPS travel in ``DATA_FRAG`` submessages, which are not processed.
* The capture point did not see the transmission, for instance because the sample was sent unicast to a reader on
  another switch port.
* The sample could not be decoded with the data type from ``-idl``, which the console reports.
  It is still in ``Messages``.

An IDL file is rejected
=======================

|eddsrecorder| prints ``Error parsing the IDL file`` and stops without processing the capture.
Check that the file is valid IDL and that every type a structure refers to is defined in the same file, and review
the naming rules in :ref:`user_manual_usage_idl_naming_policy`.

A previous recording disappeared
================================

|eddsrecorder| does not append to an existing database.
Before processing a capture it drops every table it owns in the file passed with ``-db``.
Use a different file name for each capture you want to keep.

The command exits 0 but the database is empty
=============================================

A run that processed the capture exits ``0`` even when the capture held no RTPS traffic, because an empty recording
of an empty capture is a correct result.
Look at the ``Number of processed RTPS packets`` line to tell the two apart; the causes of a count of zero are listed
above.
A capture that could not be read at all exits with a non-zero status; see :ref:`user_manual_usage_exit_status`.
