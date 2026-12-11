.. include:: ../exports/alias.include

.. _glossary:

########
Glossary
########

Non-Intrusive DDS Recorder nomenclature
=======================================

.. glossary::

    PCAP
        **Packet Capture**.
        Standard file format used by network sniffers, such as *Wireshark*, to store the captured network traffic.
        |eddsrecorder| takes a PCAP file as input.

    SQLite
        Serverless SQL database engine that keeps a whole database in a single file.
        |eddsrecorder| writes its recordings as SQLite files, which need no server or configuration.

    snaplen
        **Snapshot length**.
        Maximum number of bytes that a network sniffer stores for each packet.
        A capture taken with a limited snaplen contains truncated packets, which |eddsrecorder| discards, so take
        captures with an unlimited snapshot length.

DDS nomenclature
================

.. glossary::

    CDR
        **Common Data Representation**.
        Serialization format defined by the OMG that DDS uses to encode samples on the wire.
        |eddsrecorder| stores the CDR payload of each sample as it was sent and, with ``-queryable``, also
        deserializes it into the columns of the topic table.

    DataReader
        DDS element that subscribes to a specific Topic.
        It belongs to one and only one Participant, and it is uniquely identified by a Guid.

        See `Fast DDS documentation <https://fast-dds.docs.eprosima.com/en/latest/fastdds/dds_layer/subscriber/dataReader/dataReader.html>`__
        for further information.

    DataWriter
        DDS entity that publishes data in a specific Topic.
        It belongs to one and only one Participant, and it is uniquely identified by a Guid.

        See `Fast DDS documentation <https://fast-dds.docs.eprosima.com/en/latest/fastdds/dds_layer/publisher/dataWriter/dataWriter.html>`__
        for further information.

    Domain Id
        The Domain Id is a virtual partition for DDS networks.
        Only DomainParticipants with the same Domain Id are able to communicate with each other.
        DomainParticipants in different domains will not even discover each other.

        See `Fast DDS documentation <https://fast-dds.docs.eprosima.com/en/latest/fastdds/dds_layer/domain/domain.html>`__
        for further information.

    DomainParticipant
        A DomainParticipant is the entry point of the application to a DDS domain.
        Every DomainParticipant is linked to a single domain from its creation, and cannot change such domain.
        It also acts as a factory for Publisher, Subscriber and Topic.

        See `Fast DDS documentation <https://fast-dds.docs.eprosima.com/en/latest/fastdds/dds_layer/domain/domainParticipant/domainParticipant.html>`__
        for further information.

    Endpoint
        DDS element that publishes or subscribes in a specific Topic.
        Endpoint kinds are *DataWriter* or *DataReader*.

    Guid
        **Global Unique Identifier**.
        Identifies a DDS entity (DomainParticipant, DataWriter or DataReader).
        It is made of a GuidPrefix, shared by a participant and all its entities, and an EntityId, which identifies
        the entity inside its participant.

    GuidPrefix
        First part of a :term:`Guid`, shared by a participant and all its entities.
        It identifies a DDS participant.

    IDL
        **Interface Definition Language**.
        Language defined by the OMG to describe the data types exchanged over DDS.
        An IDL file given with the ``-idl`` argument is the only source of data types for |eddsrecorder|, which
        reads no type description from the RTPS traffic.

    QoS
        **Quality of Service**.
        Set of policies that configure the behavior of a DDS entity, such as its reliability or its durability.
        Endpoints announce their QoS during discovery; |eddsrecorder| records their reliability, durability and
        ownership, and drops the other policies.

    RTPS
        **Real-Time Publish-Subscribe**.
        Wire protocol defined by the OMG that DDS implementations use to communicate over the network.
        |eddsrecorder| dissects this protocol to reconstruct the DDS traffic.

    Sample
        A single data value published on a :term:`Topic`.
        ``Messages`` holds one row per sample, while ``MessagesCapture`` holds one row per transmission observed in
        the capture, so a sample sent to several destinations has several rows there.

    SEDP
        **Simple Endpoint Discovery Protocol**.
        Phase of the RTPS discovery in which participants announce their :term:`DataWriter`\ s and
        :term:`DataReader`\ s, together with the topic and data type each of them uses.
        |eddsrecorder| uses these messages to know which topic each sample belongs to.

    SPDP
        **Simple Participant Discovery Protocol**.
        Phase of the RTPS discovery in which :term:`DomainParticipant`\ s announce their own existence, before
        exchanging endpoint information through :term:`SEDP`.
        These announcements are not recorded by |eddsrecorder|.

    Topic
        DDS isolation abstraction to encapsulate subscriptions and publications.
        Each Topic is uniquely identified by a topic name and a topic type name (name of the data type it transmits).

        See `Fast DDS documentation <https://fast-dds.docs.eprosima.com/en/latest/fastdds/dds_layer/topic/topic.html>`__
        for further information.

Networking nomenclature
=======================

.. glossary::

    LAN
        **Local Area Network**

    MCAP
        Container file format for timestamped message streams, defined at `mcap.dev <https://mcap.dev/>`_.
        It stores the messages of several topics in one file, each topic described by a schema, and is the format
        *eProsima DDS Record & Replay* writes.
        |eddsrecorder| produces it with the ``-mcap`` argument.

    Linux cooked capture
        Link layer that the Linux ``any`` pseudo-interface uses instead of Ethernet, because the packets it delivers
        may come from interfaces with different link layers.
        It exists in two versions, ``LINUX_SLL`` and ``LINUX_SLL2``, both understood by |eddsrecorder|.

    libpcap
        Library used to read packet capture files.
        |eddsrecorder| relies on it to iterate over the packets of the :term:`PCAP` file.

    PCAP file rotation
        Practice of splitting a long capture into several files.
        |eddsrecorder| processes one file per run, so each file produces its own database.

    Switch debug port
        Port of a network switch configured to mirror the traffic of the other ports.
        You need to sniff this port to capture all the traffic of a DDS network; elsewhere a sniffer only gets the
        traffic addressed to its own node.
