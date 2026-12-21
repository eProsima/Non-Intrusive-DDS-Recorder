.. include:: ../exports/alias.include
.. include:: ../exports/roles.include

.. _user_manual_use_cases:

#########
Use cases
#########

Most ways of looking inside a running DDS system involve joining it: a monitoring subscriber, a logging application, a
debug tool that creates its own :term:`DomainParticipant`.
That works well during development, but sometimes adding an entity to the domain is undesirable, impractical or not
allowed.
|eddsrecorder| is meant for those cases: it rebuilds the session from the traffic, and the system under study is never
touched.

This section covers when that trade-off pays off, and when another approach fits better.

.. _user_manual_use_cases_observer_effect:

*************************
Why non-intrusive matters
*************************

A subscriber attached to a DDS domain changes the system it is meant to observe:

* **It triggers discovery.**
  The new participant announces itself, every existing participant exchanges :term:`SPDP` and :term:`SEDP` traffic
  with it, and each one re-evaluates its endpoint matching.

* **It makes publishers do more work.**
  Once a new :term:`DataReader` matches, the matched :term:`DataWriter`\ s have to deliver samples to one more
  destination.
  With a reliable :term:`QoS` they also keep samples in history for the new reader and answer its acknowledgments,
  which can change the timing seen by the readers that were already there.

* **It consumes bandwidth and CPU on the observed nodes.**
  The extra copies travel over the same network, and the serialization work happens in the publishing application.

These effects are usually small, but they are enough to make a timing-sensitive or intermittent problem impossible to
pin down: the moment you attach the tool, the symptom changes.

With |eddsrecorder| nobody joins the domain.
A network sniffer on a mirror port takes the capture, the DDS nodes never learn that anyone is listening, and the
recording shows the real behavior and timing of the system.

.. _user_manual_use_cases_when:

**************
When to use it
**************

Recording a production system
=============================

|eddsrecorder| was designed for this case.
A deployed system runs an agreed set of processes on an agreed set of hosts.
The operator may forbid adding a recorder, adding one may require a change control procedure, or the nodes may be
embedded devices with no room for another process.

The capture is taken on the network instead, and nothing on the nodes changes.
The analysis then happens offline, on a different machine, at whatever pace the investigation needs.

Investigating intermittent or hard to reproduce failures
========================================================

You cannot catch a failure that happens once a day by attaching a debugger when it occurs, because by then the
evidence is gone.
If you capture continuously and keep the recent capture files, you have the traffic that led up to the incident, and
|eddsrecorder| turns it into a database you can query afterwards.

:term:`PCAP file rotation` is the usual way of keeping a bounded amount of capture on disk.

Diagnosing discovery and matching problems
==========================================

When a DataReader never receives anything, you need to find where the chain broke: the writer never announced itself,
the announcement never reached the reader host, the two matched but no data followed, or the data went somewhere else.

With ``-queryable`` the discovery messages are recorded as they were sent.
The ``DiscoveryMessages`` table shows which endpoint was announced, from which IP and to which IP, and the
``Endpoints`` table shows the resulting view of the system.
:ref:`user_manual_querying_database_entities` collects the queries.

Interoperability between DDS implementations
============================================

When two vendors are supposed to interoperate, the wire shows what each side actually sent, whatever each library
believes it sent.

|eddsrecorder| records the topic name and the type name as each side announced them, so a mismatch in either shows up
in ``Topics`` and ``Endpoints``.
The ``idl`` column of ``Types`` holds the type definition in readable IDL, taken from the file given with ``-idl``.

Characterizing traffic and timing
=================================

Every sample carries the sniffer timestamp, and that timestamp comes from a single clock for the whole capture.
That makes it easy to answer questions that are awkward to answer from inside the applications:

* At what period is a topic actually published, and how much does it vary?
* How many times does the same sample travel on the wire, and to how many destinations?
* Which participant produces most of the traffic on a topic?

:ref:`user_manual_querying_database_samples` works through these queries against the example capture.

.. note::

    ``Messages`` holds one row per sample, however many times it was sent.
    The repeated transmissions are in ``MessagesCapture``, which ``-queryable`` adds, with one row each time a sample
    traveled.
    Keep the two apart when you count: the first answers how many samples were written, the second how much traffic
    they caused.
    A packet can carry several samples, so count packets with ``COUNT(DISTINCT packet_id)`` rather than
    ``COUNT(*)``.

Producing evidence from a test run
==================================

A capture taken during a test campaign becomes an ordinary SQL dataset once it is recorded.
You can archive it next to the test report, compare it against the dataset of a previous run, or check it with
assertions written in any language that can open a SQLite file.

This is often easier than instrumenting the applications: the software under test does not change, and the result has
the same shape whichever DDS implementation is used.

.. _user_manual_use_cases_alternatives:

*********************************
When another approach fits better
*********************************

Non-intrusive recording only sees what crosses the network, and cannot do anything that requires being part of the
domain.
The table below lists the situations where it is the wrong tool, so you can decide before taking the capture.

.. list-table::
    :header-rows: 1
    :widths: 34 66

    *   - Situation
        - Why non-intrusive recording does not help

    *   - You need to react while the |br|
          system is running.
        - |eddsrecorder| processes a capture file after the fact. |br|
          Live monitoring requires a tool that is part of the domain.

    *   - The samples are large.
        - Samples big enough to be fragmented by RTPS travel in |br|
          ``DATA_FRAG`` submessages, which are not recorded.

    *   - The traffic is protected with |br|
          DDS Security.
        - The payload is encrypted on the wire and cannot be decoded |br|
          without the keys.

    *   - The applications share a host and |br|
          use shared memory or |br|
          intra-process delivery.
        - That traffic never reaches the network, so no sniffer can |br|
          observe it. Forcing the UDP transport changes the system, |br|
          which defeats the purpose.

    *   - You need the QoS policies of |br|
          each endpoint.
        - Reliability, durability and ownership are |br|
          recorded; every other policy an |br|
          announcement carries is dropped.

    *   - You cannot reach a capture point |br|
          that sees the traffic.
        - A sniffer on an ordinary node only observes the traffic |br|
          addressed to that node. |br|
          See :ref:`user_manual_capturing_traffic_where`.

:ref:`user_manual_limitations` describes each of these limits in full, together with the symptoms they produce in a
recording.

.. _user_manual_use_cases_workflow:

******************
A typical workflow
******************

Whatever the use case, the steps are the same, and each one has its own section in this manual:

#. Choose the capture point and configure the sniffer so that the traffic of interest is captured whole.
   See :ref:`user_manual_capturing_traffic`.

#. Start the capture before the applications.
   The topic of each sample is learned from the discovery traffic, so the capture has to include the discovery phase
   as well as the data.

#. Record the capture into a database with |eddsrecorder|, passing the IDL file of the data types if you want them
   described.
   See :ref:`user_manual_usage`.

#. Query the database to answer the question that motivated the recording.
   See :ref:`user_manual_querying_database`.
