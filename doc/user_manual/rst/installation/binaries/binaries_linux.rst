.. include:: ../../exports/alias.include

.. _installation_manual_linux_binaries:

################################
Linux installation from binaries
################################

This page explains how to install |eddsrecorder| on Linux from the binary package.
To build it yourself instead, see :ref:`installation_manual_linux_sources`.

.. _installation_manual_linux_binaries_install:

*******
Install
*******

The latest release of |eddsrecorder| for Linux is available in the *Downloads* section of the
`eProsima website <https://eprosima.com/index.php/downloads-all>`_.
Once downloaded, install the package with ``apt``, which also installs the system libraries it depends on:

.. parsed-literal::

    sudo apt update && sudo apt install ./ni-ddsrecorder-\ |release|\ _amd64.deb

.. _installation_manual_linux_binaries_contents:

Contents
========

The package installs:

* ``ni_ddsrecorder``, the application itself.
* ``examples/HelloWorld``, the capture, IDL file and reference databases used in :ref:`user_manual_usage_example`.
* :code:`fastcdr`, the |efastcdr| library, which serializes and deserializes according to the
  `standard CDR <https://www.omg.org/cgi-bin/doc?formal/02-06-51>`_ format.
* :code:`fastdds`, the |efastdds| library, which |eddsrecorder| uses to parse the IDL file given with ``-idl`` and
  to decode the samples. |eddsrecorder| never joins a DDS domain with it.
* :code:`foonathan_memory_vendor`, an STL compatible C++ memory allocator
  `library <https://github.com/foonathan/memory>`_ that |efastdds| depends on.

.. _installation_manual_linux_binaries_dependencies:

System dependencies
===================

``apt`` resolves these from the distribution repositories when it installs the package:

.. list-table::
    :header-rows: 1
    :widths: 30 70

    *   - Library
        - Purpose

    *   - `libpcap <https://www.tcpdump.org/>`_
        - Reads the :term:`PCAP` capture file.

    *   - `SQLite3 <https://www.sqlite.org/>`_
        - Stores the recording.

    *   - `Boost <https://www.boost.org/>`_
        - Utility libraries (*chrono*, *date_time*, *thread* and *system*).

    *   - `LZ4 <https://lz4.org/>`_ and `Zstandard <https://facebook.github.io/zstd/>`_
        - Compress the chunks of an :term:`MCAP` recording.

.. _installation_manual_linux_binaries_verify:

**************************
Verifying the installation
**************************

Print the application help to check that the installation succeeded and that every shared library is found:

.. code-block:: bash

    ni_ddsrecorder -help

The command prints the list of accepted arguments, described in :ref:`user_manual_usage_application_arguments`.
If the loader reports that a shared library is missing, refresh the linker cache with ``sudo ldconfig`` and try again.
