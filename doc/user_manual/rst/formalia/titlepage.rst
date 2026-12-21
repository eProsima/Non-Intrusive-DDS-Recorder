#################################################
eProsima Non-Intrusive DDS Recorder Documentation
#################################################

.. image:: /rst/figures/eprosima_logo.svg
  :height: 100px
  :width: 100px
  :align: left
  :alt: eProsima
  :target: http://www.eprosima.com/

*eProsima Non-Intrusive DDS Recorder* records the DDS traffic of a network without taking part in it, so you can test,
analyze or log a DDS distributed system without adding any participant or service to it.
Since nothing is added to the network, the recording shows the real behavior and timing of the system.

*eProsima Non-Intrusive DDS Recorder* sniffs the DDS wire protocol (RTPS) instead of subscribing to the topics of
interest.
It dissects the protocol, works out which DataWriters and DataReaders exist and which topics and data types they use,
and stores every exchanged sample in a `SQLite <https://www.sqlite.org/>`_ database that any standard SQL client can
open.

##################
Commercial support
##################

Looking for commercial support? Write to us at info@eprosima.com.

Find out more about us at `eProsima's webpage <https://eprosima.com/>`__.

########
Overview
########

The application has three main features:

* **Non-intrusive capture**.
  The traffic comes from a packet capture (:term:`PCAP`) file produced by a network sniffer, so no DDS entity is
  created and the observed system is left untouched.
  To capture all the traffic in a network, sniff the switch debug port; anywhere else you only get the traffic
  addressed to the node where the sniffer runs.

* **Automatic entity discovery**.
  DDS announces its entities through an automatic discovery process.
  *eProsima Non-Intrusive DDS Recorder* reads that discovery traffic to learn which topics exist and which
  DataWriters and DataReaders serve them, so every captured sample can be attributed to a topic.

* **SQL output**.
  Every sample is stored in a :term:`SQLite` database in the format of *eProsima DDS Record & Replay*, so a recording
  can be opened with the *eProsima DDS Monitor* and replayed.
  Supply an :term:`IDL` file with the type definitions and ask for ``-queryable``, and each topic also gets a table
  with one column per member of its data type, ready to be queried, filtered and post-processed with any tool that
  reads SQLite.
  The same recording can be written as an :term:`MCAP` file instead.

.. note::

    This release needs an external sniffer, such as *Wireshark*, to save the network traffic into a standard packet
    capture file.
    Future releases will include a built-in sniffer to process the network packets in real time.

A recording session has three steps: capture the traffic with a sniffer, run the application on the resulting file,
and query the database it produces.

.. code-block:: bash

    # 1. Capture the DDS traffic, keeping whole packets
    sudo tcpdump -i eth0 -s 0 -w capture.pcap udp

    # 2. Translate the capture into a SQLite database
    ni_ddsrecorder -db session.db capture.pcap

    # 3. Query the result
    sqlite3 session.db "SELECT name, type FROM Topics;"

#################################
Contributing to the documentation
#################################

*Non-Intrusive DDS Recorder Documentation* is an open source project, and contributions are welcome, whether they are
feedback or new content.
To contribute, please follow the
`Contribution Guidelines <https://github.com/eProsima/all-docs/blob/master/CONTRIBUTING.md>`_ in our GitHub
repository.

##############################
Structure of the documentation
##############################

* :ref:`Installation Manual <installation_manual_linux_binaries>`: how to install the binary packages on Linux and
  Windows, how to build from sources, and the CMake options.
* :ref:`User Manual <user_manual_introduction>`: how the tool works, when to use it, how to obtain a usable capture,
  the command line reference, the structure of the generated database and MCAP file, the supported data types, SQL
  recipes to analyze a recorded session, and the limitations of the current release.
* :ref:`Release Notes <notes>`: what changed in each version, and the supported platforms, databases, DDS
  implementations and capture formats.
* :ref:`Glossary <glossary>`: the terms used throughout this documentation.

If you are new to the tool, start with :ref:`user_manual_introduction`, which explains what the application records
and links to the rest of the User Manual in reading order.
