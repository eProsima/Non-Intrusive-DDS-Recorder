.. include:: ../../exports/alias.include

.. _installation_manual_windows_sources:

#################################
Windows installation from sources
#################################

This page explains how to build and install |eddsrecorder| on Windows from its sources.
The build produces these packages:

* :code:`foonathan_memory_vendor`, an STL compatible C++ memory allocator
  `library <https://github.com/foonathan/memory>`_ that |efastdds| depends on.
* :code:`fastcdr`, the |efastcdr| library, which serializes and deserializes according to the
  `standard CDR <https://www.omg.org/cgi-bin/doc?formal/02-06-51>`_ format.
* :code:`fastdds`, the |efastdds| library, which |eddsrecorder| uses to parse the IDL file given with ``-idl`` and
  to decode the samples. |eddsrecorder| never joins a DDS domain with it.
* :code:`ni_ddsrecorder`, the application itself.

First make sure the :ref:`installation_manual_windows_sources_requirements` and
:ref:`installation_manual_windows_sources_dependencies` below are met.
Then build either with :ref:`colcon <installation_manual_windows_sources_colcon>`, which builds everything in one
step, or with :ref:`CMake <installation_manual_windows_sources_cmake>`, one package at a time.

.. _installation_manual_windows_sources_requirements:

************
Requirements
************

Visual Studio
=============

`Visual Studio <https://visualstudio.microsoft.com/>`_ provides the C++ compiler.
Select the *Desktop development with C++* workload when installing it.
If Visual Studio is already installed without it, open *Tools* > *Get Tools and Features*, enable
*Desktop development with C++* in the *Workloads* tab, and click *Modify*.

Chocolatey
==========

`Chocolatey <https://chocolatey.org/>`_ is a Windows package manager, used below to install Boost.
Download and install it from its website.

CMake, pip3 and git
===================

These tools are needed to download and build |eddsrecorder| and its dependencies from the command line.
Install `CMake <https://cmake.org>`_ 3.20 or newer, `pip3 <https://docs.python.org/3/installing/index.html>`_ and
`git <https://git-scm.com/>`_ following the instructions on their websites, and add their executables to the
``PATH`` from the *Edit the system environment variables* control panel.

.. _installation_manual_windows_sources_dependencies:

************
Dependencies
************

The |efastdds| dependencies, Asio and TinyXML2, need no installation: the commands below build |efastdds| with the
copies it carries as Git submodules.

Npcap SDK and runtime
=====================

|eddsrecorder| reads capture files through :term:`libpcap`, which on Windows comes from *Npcap*.
Building needs the headers and import libraries of the *Npcap SDK*, and running needs the DLLs of the *Npcap*
runtime.

#. Download the *Npcap SDK* from the `Npcap website <https://npcap.com/#download>`_ and extract it, for example to
   ``C:\npcap-sdk``.
   That folder is the value of the ``WINPCAP_ROOT`` CMake option used below.

#. Download and install the *Npcap* runtime from the same page.
   See :ref:`installation_manual_requirements_windows` for why it has to be *Npcap* and not *WinPcap*.

Boost
=====

|eddsrecorder| uses the *chrono*, *date_time*, *thread* and *system* Boost libraries.
Install the prebuilt Boost package for your Visual Studio toolset from an administrative *PowerShell*, for example
for Visual Studio 2022:

.. code-block:: powershell

    choco install -y boost-msvc-14.3

The package installs Boost in a folder such as ``C:\local\boost_1_87_0``, with the libraries in its
``lib64-msvc-14.3`` subfolder.
Point CMake at both and add the libraries to the ``PATH``, so that the application finds the Boost DLLs at run time.
The build commands below run in a *Developer Command Prompt*, so set the variables there, in the same prompt:

.. code-block:: bat

    set BOOST_ROOT=C:\local\boost_1_87_0
    set BOOST_LIBRARYDIR=%BOOST_ROOT%\lib64-msvc-14.3
    set PATH=%BOOST_LIBRARYDIR%;%PATH%

Adjust the folder name to the version actually installed.
``set`` lasts only as long as the prompt; to have the three variables in every new prompt, set them from the
*Edit the system environment variables* control panel instead.

LZ4 and Zstandard (optional)
============================

The :term:`MCAP` output needs the LZ4 and Zstandard development files.
CMake looks for ``lz4frame.h``, ``zstd.h`` and the two libraries in its standard search paths, which include
``CMAKE_PREFIX_PATH``.
If it does not find them, the build still succeeds and the resulting binary has no ``-mcap`` argument.
See :ref:`user_manual_mcap_output_build`.

.. _installation_manual_windows_sources_colcon:

*******************
Colcon installation
*******************

`colcon <https://colcon.readthedocs.io/en/released/>`_ is a command line tool based on CMake that builds sets of
software packages.
This section uses it to build |eddsrecorder| together with |efastdds|, |efastcdr| and foonathan memory.

.. important::

    Run colcon inside a *Developer Command Prompt*, which you can find in the start menu.
    The commands on this page use its ``cmd.exe`` syntax (``%VARIABLE%`` and ``^`` line continuations), so they do
    not work as written in *Developer PowerShell*.

#. Install colcon and `vcstool <https://pypi.org/project/vcstool/>`_:

   .. code-block:: bat

       pip3 install -U colcon-common-extensions vcstool

   and add the folder holding the ``vcs`` executable to the ``PATH`` from the
   *Edit the system environment variables* control panel.

#. Create a workspace, clone |eddsrecorder| into it, and import its dependencies with the repos file it ships:

   .. code-block:: bat

       mkdir %USERPROFILE%\NI-DDSRecorder\src
       cd %USERPROFILE%\NI-DDSRecorder
       git clone https://github.com/eProsima/Non-Intrusive-DDS-Recorder.git src\ni_ddsrecorder
       vcs import src --input src\ni_ddsrecorder\ni_ddsrecorder.repos

#. Build the packages, passing the location of the *Npcap SDK* and of Boost:

   .. code-block:: bat

       colcon build --packages-up-to ni_ddsrecorder --cmake-args -DCMAKE_BUILD_TYPE=Release ^
           -DWINPCAP_ROOT=C:\npcap-sdk -DBOOST_ROOT=%BOOST_ROOT% ^
           -DTHIRDPARTY_Asio=FORCE -DTHIRDPARTY_TinyXML2=FORCE -DTHIRDPARTY_UPDATE=ON

.. note::

    colcon passes CMake options through to each package, so any of the :ref:`installation_manual_cmake_options` can
    be added after ``--cmake-args``.
    See the `CMake specific arguments
    <https://colcon.readthedocs.io/en/released/reference/verb/build.html#cmake-specific-arguments>`_ in the colcon
    manual for the syntax.

.. _installation_manual_windows_sources_colcon_run:

Run the application
===================

The colcon workspace has to be sourced before running ``ni_ddsrecorder``, so that the prompt finds the executable
and the |efastdds| and |efastcdr| libraries.
In every new prompt, run:

.. code-block:: bat

    %USERPROFILE%\NI-DDSRecorder\install\setup.bat

Then check the installation with ``ni_ddsrecorder -help``.
The Boost libraries and the *Npcap* DLLs also have to be on the ``PATH``; see
:ref:`installation_manual_windows_sources_dependencies`.

.. _installation_manual_windows_sources_cmake:

******************
CMake installation
******************

This section builds each package with `CMake <https://cmake.org>`_, either
:ref:`locally <installation_manual_windows_sources_cmake_local>` or
:ref:`globally <installation_manual_windows_sources_cmake_global>`.
Run the commands in a *Developer Command Prompt*, as for colcon.

.. _installation_manual_windows_sources_cmake_local:

Local installation
==================

#. Create a directory to download and build |eddsrecorder| and its dependencies:

   .. code-block:: bat

       mkdir %USERPROFILE%\NI-DDSRecorder

#. Clone the following dependencies and build them with CMake.

   * `Foonathan memory vendor <https://github.com/eProsima/foonathan_memory_vendor>`_

     .. code-block:: bat

         cd %USERPROFILE%\NI-DDSRecorder
         git clone https://github.com/eProsima/foonathan_memory_vendor.git
         cd foonathan_memory_vendor
         mkdir build && cd build
         cmake .. -DCMAKE_INSTALL_PREFIX=%USERPROFILE%\NI-DDSRecorder\install
         cmake --build . --config Release --target install

   * `Fast CDR <https://github.com/eProsima/Fast-CDR>`_

     .. code-block:: bat

         cd %USERPROFILE%\NI-DDSRecorder
         git clone https://github.com/eProsima/Fast-CDR.git
         cd Fast-CDR
         mkdir build && cd build
         cmake .. -DCMAKE_INSTALL_PREFIX=%USERPROFILE%\NI-DDSRecorder\install
         cmake --build . --config Release --target install

   * `Fast DDS <https://github.com/eProsima/Fast-DDS>`_

     .. code-block:: bat

         cd %USERPROFILE%\NI-DDSRecorder
         git clone https://github.com/eProsima/Fast-DDS.git
         cd Fast-DDS
         mkdir build && cd build
         cmake .. -DCMAKE_INSTALL_PREFIX=%USERPROFILE%\NI-DDSRecorder\install ^
             -DCMAKE_PREFIX_PATH=%USERPROFILE%\NI-DDSRecorder\install ^
             -DTHIRDPARTY_Asio=FORCE -DTHIRDPARTY_TinyXML2=FORCE -DTHIRDPARTY_UPDATE=ON
         cmake --build . --config Release --target install

#. Once all the dependencies are installed, build |eddsrecorder|:

   .. code-block:: bat

       cd %USERPROFILE%\NI-DDSRecorder
       git clone https://github.com/eProsima/Non-Intrusive-DDS-Recorder.git
       cd Non-Intrusive-DDS-Recorder
       mkdir build && cd build
       cmake .. -DCMAKE_INSTALL_PREFIX=%USERPROFILE%\NI-DDSRecorder\install ^
           -DCMAKE_PREFIX_PATH=%USERPROFILE%\NI-DDSRecorder\install ^
           -DWINPCAP_ROOT=C:\npcap-sdk -DBOOST_ROOT=%BOOST_ROOT%
       cmake --build . --config Release --target install

The branches of the dependencies that a given version of |eddsrecorder| is known to build with are listed in its
``ni_ddsrecorder.repos`` file.

.. _installation_manual_windows_sources_cmake_global:

Global installation
===================

To install system-wide instead, remove the ``CMAKE_INSTALL_PREFIX`` and ``CMAKE_PREFIX_PATH`` flags from every
configuration step.
Each package then goes to its own folder under ``C:\Program Files``, and installing there needs an administrator
prompt.

.. _installation_manual_windows_sources_cmake_run:

Run the application
===================

Windows finds DLLs through the ``PATH``.
Open the *Edit the system environment variables* control panel and add to the ``PATH`` the folders holding
``ni_ddsrecorder.exe`` and the |efastdds| and |efastcdr| DLLs.
For a local installation that is ``%USERPROFILE%\NI-DDSRecorder\install\bin``; for a global one, the ``bin``
folders under ``C:\Program Files\ni_ddsrecorder``, ``C:\Program Files\fastdds`` and ``C:\Program Files\fastcdr``.
The Boost libraries and the *Npcap* DLLs have to be on the ``PATH`` as well.

Then open a new prompt and check the installation with ``ni_ddsrecorder -help``.
