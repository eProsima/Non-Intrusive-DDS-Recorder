.. include:: ../../exports/alias.include

.. _installation_manual_windows_binaries:

##################################
Windows installation from binaries
##################################

This page explains how to install |eddsrecorder| on Windows from the binary installer.
To build it yourself instead, see :ref:`installation_manual_windows_sources`.

.. _installation_manual_windows_binaries_requirements:

************
Requirements
************

.. _installation_manual_requirements_windows:

Packet capture runtime
======================

|eddsrecorder| reads capture files through :term:`libpcap`, which on Windows comes from a separate runtime that the
installer does not include.
Install `Npcap <https://npcap.com/>`_, which provides ``wpcap.dll`` and ``Packet.dll``.

.. important::

    Install *Npcap* rather than the older *WinPcap*.
    *WinPcap* 4.1.3, its last release, embeds libpcap 1.0, which predates the ``pcapng`` format that recent versions
    of *Wireshark* write by default.
    With it |eddsrecorder| cannot open a ``pcapng`` capture at all.
    See :ref:`user_manual_capturing_traffic_formats`.

*Npcap* installs its DLLs in ``C:\Windows\System32\Npcap``, which is not on the ``PATH`` by default.
Either check *Install Npcap in WinPcap API-compatible Mode* when installing it, or add that folder to the ``PATH``
from the *Edit the system environment variables* control panel.

|eddsrecorder| only reads capture files and never opens a network interface, so it only uses these two libraries.
The capture driver that *Npcap* also installs is for the sniffer that produces the file.

Microsoft Visual C++ Redistributable
====================================

|eddsrecorder| needs the latest *Microsoft Visual C++ Redistributable* package.
The installer checks whether it is present and, if it is not, offers to install it.

.. _installation_manual_windows_binaries_install:

*******
Install
*******

The latest release of |eddsrecorder| for Windows is available in the *Downloads* section of the
`eProsima website <https://eprosima.com/index.php/downloads-all>`_:

.. parsed-literal::

    eProsima_NI_DDSRecorder-\ |release|\ -Win64.exe

Run the installer and follow the instructions on screen.
When it asks whether to add |eddsrecorder| to the ``PATH``, accept, so that ``ni_ddsrecorder`` can be run from any
command prompt.

.. _installation_manual_windows_binaries_contents:

Contents
========

The installer deploys:

* ``ni_ddsrecorder.exe``, the application itself.
* ``examples\HelloWorld``, the capture, IDL file and reference databases used in :ref:`user_manual_usage_example`.
* The |efastcdr| and |efastdds| libraries, which |eddsrecorder| uses to parse the IDL file given with ``-idl`` and
  to decode the samples. |eddsrecorder| never joins a DDS domain with them.
* The `Boost <https://www.boost.org/>`_ libraries it links against.

SQLite is compiled into the executable, so it needs no separate library.

.. _installation_manual_windows_binaries_verify:

**************************
Verifying the installation
**************************

Open a new command prompt, so that it picks up the updated ``PATH``, and print the application help:

.. code-block:: bat

    ni_ddsrecorder -help

The command prints the list of accepted arguments, described in :ref:`user_manual_usage_application_arguments`.
If Windows reports that ``wpcap.dll`` was not found, *Npcap* is not installed.
