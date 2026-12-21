.. include:: ../../exports/alias.include
.. include:: ../../exports/roles.include

.. _installation_manual_linux_sources:

###############################
Linux installation from sources
###############################

This page explains how to build and install |eddsrecorder| on Linux from its sources.
The build produces these packages:

* :code:`foonathan_memory_vendor`, an STL compatible C++ memory allocator
  `library <https://github.com/foonathan/memory>`_ that |efastdds| depends on.
* :code:`fastcdr`, the |efastcdr| library, which serializes and deserializes according to the
  `standard CDR <https://www.omg.org/cgi-bin/doc?formal/02-06-51>`_ format.
* :code:`fastdds`, the |efastdds| library, which |eddsrecorder| uses to parse the IDL file given with ``-idl`` and
  to decode the samples. |eddsrecorder| never joins a DDS domain with it.
* :code:`ni_ddsrecorder`, the application itself.

First make sure the :ref:`installation_manual_linux_sources_requirements` and
:ref:`installation_manual_linux_sources_dependencies` below are met.
Then build either with :ref:`colcon <installation_manual_linux_sources_colcon>`, which builds everything in one
step, or with :ref:`CMake <installation_manual_linux_sources_cmake>`, one package at a time.

.. _installation_manual_linux_sources_requirements:

************
Requirements
************

CMake, g++, pip3, wget and git
==============================

These packages provide the tools needed to download and build |eddsrecorder| and its dependencies from the command
line.
Install `CMake <https://cmake.org>`_ 3.20 or newer, `g++ <https://gcc.gnu.org/>`_ with C++17 support,
`pip3 <https://docs.python.org/3/installing/index.html>`_, `wget <https://www.gnu.org/software/wget/>`_ and
`git <https://git-scm.com/>`_ with the package manager of your Linux distribution.
For example, on Ubuntu:

.. code-block:: bash

    sudo apt install cmake g++ python3-pip wget git

.. _installation_manual_requirements_linux:
.. _installation_manual_linux_sources_dependencies:

************
Dependencies
************

|efastdds| libraries
====================

|efastdds| needs Asio, a C++ library for network and low-level I/O programming, TinyXML2, a small C++ XML parser,
and OpenSSL.
On Ubuntu:

.. code-block:: bash

    sudo apt install libasio-dev libtinyxml2-dev libssl-dev

|eddsrecorder| libraries
========================

.. list-table::
    :header-rows: 1
    :widths: 22 43 35

    *   - Dependency
        - Purpose
        - Debian/Ubuntu package

    *   - `libpcap <https://www.tcpdump.org/>`_
        - Reads the :term:`PCAP` capture file.
        - ``libpcap-dev``

    *   - `SQLite3 <https://www.sqlite.org/>`_
        - Stores the recording.
        - ``libsqlite3-dev``

    *   - `Boost <https://www.boost.org/>`_
        - Utility libraries (*chrono*, |br|
          *date_time*, *thread* and *system*).
        - ``libboost-chrono-dev``, |br|
          ``libboost-date-time-dev``, |br|
          ``libboost-thread-dev``, |br|
          ``libboost-system-dev``

    *   - `LZ4 <https://lz4.org/>`_ and |br|
          `Zstandard <https://facebook.github.io/zstd/>`_
        - Compress the chunks of an |br|
          :term:`MCAP` recording. |br|
          Optional; see |br|
          :ref:`user_manual_mcap_output_build`.
        - ``liblz4-dev``, |br|
          ``libzstd-dev``

On Ubuntu all of them can be installed with a single command:

.. code-block:: bash

    sudo apt install libpcap-dev libsqlite3-dev libboost-chrono-dev libboost-date-time-dev \
        libboost-thread-dev libboost-system-dev liblz4-dev libzstd-dev

Without the last two you only lose the :term:`MCAP` output: the build still succeeds, and the resulting binary has
no ``-mcap`` argument.

.. _installation_manual_linux_sources_colcon:

*******************
Colcon installation
*******************

`colcon <https://colcon.readthedocs.io/en/released/>`_ is a command line tool based on CMake that builds sets of
software packages.
This section uses it to build |eddsrecorder| together with |efastdds|, |efastcdr| and foonathan memory.

#. Install colcon and `vcstool <https://pypi.org/project/vcstool/>`_:

   .. code-block:: bash

       pip3 install -U colcon-common-extensions vcstool

   .. note::

       As a non-root user, ``pip3`` may install the ``colcon`` and ``vcs`` executables in ``$HOME/.local/bin``.
       Make sure that directory is in your ``PATH``.
       On distributions that protect the system Python, such as Ubuntu 24.04, install them in a virtual environment
       or with ``pipx`` instead.

#. Create a workspace, clone |eddsrecorder| into it, and import its dependencies with the repos file it ships:

   .. code-block:: bash

       mkdir -p ~/NI-DDSRecorder/src
       cd ~/NI-DDSRecorder
       git clone https://github.com/eProsima/Non-Intrusive-DDS-Recorder.git src/ni_ddsrecorder
       vcs import src < src/ni_ddsrecorder/ni_ddsrecorder.repos

#. Build the packages:

   .. code-block:: bash

       colcon build --packages-up-to ni_ddsrecorder --cmake-args -DCMAKE_BUILD_TYPE=Release

.. note::

    colcon passes CMake options through to each package, so any of the :ref:`installation_manual_cmake_options` can
    be added after ``--cmake-args``.
    See the `CMake specific arguments
    <https://colcon.readthedocs.io/en/released/reference/verb/build.html#cmake-specific-arguments>`_ in the colcon
    manual for the syntax.

.. _installation_manual_linux_sources_colcon_run:

Run the application
===================

The colcon workspace has to be sourced before running ``ni_ddsrecorder``, so that the shell finds the executable
and the |efastdds| and |efastcdr| libraries.
You can either source it in every new shell:

.. code-block:: bash

    source ~/NI-DDSRecorder/install/setup.bash

or add that line to your ``~/.bashrc`` once:

.. code-block:: bash

    echo 'source ~/NI-DDSRecorder/install/setup.bash' >> ~/.bashrc

Then check the installation with ``ni_ddsrecorder -help``.

.. _installation_manual_linux_sources_cmake:

******************
CMake installation
******************

This section builds each package with `CMake <https://cmake.org>`_, either
:ref:`locally <installation_manual_linux_sources_cmake_local>` or
:ref:`globally <installation_manual_linux_sources_cmake_global>`.

.. _installation_manual_linux_sources_cmake_local:

Local installation
==================

#. Create a directory to download and build |eddsrecorder| and its dependencies:

   .. code-block:: bash

       mkdir ~/NI-DDSRecorder

#. Clone the following dependencies and build them with CMake.

   * `Foonathan memory vendor <https://github.com/eProsima/foonathan_memory_vendor>`_

     .. code-block:: bash

         cd ~/NI-DDSRecorder
         git clone https://github.com/eProsima/foonathan_memory_vendor.git
         mkdir foonathan_memory_vendor/build
         cd foonathan_memory_vendor/build
         cmake .. -DCMAKE_INSTALL_PREFIX=~/NI-DDSRecorder/install -DBUILD_SHARED_LIBS=ON
         cmake --build . --target install

   * `Fast CDR <https://github.com/eProsima/Fast-CDR>`_

     .. code-block:: bash

         cd ~/NI-DDSRecorder
         git clone https://github.com/eProsima/Fast-CDR.git
         mkdir Fast-CDR/build
         cd Fast-CDR/build
         cmake .. -DCMAKE_INSTALL_PREFIX=~/NI-DDSRecorder/install
         cmake --build . --target install

   * `Fast DDS <https://github.com/eProsima/Fast-DDS>`_

     .. code-block:: bash

         cd ~/NI-DDSRecorder
         git clone https://github.com/eProsima/Fast-DDS.git
         mkdir Fast-DDS/build
         cd Fast-DDS/build
         cmake .. -DCMAKE_INSTALL_PREFIX=~/NI-DDSRecorder/install -DCMAKE_PREFIX_PATH=~/NI-DDSRecorder/install
         cmake --build . --target install

#. Once all the dependencies are installed, build |eddsrecorder|:

   .. code-block:: bash

       cd ~/NI-DDSRecorder
       git clone https://github.com/eProsima/Non-Intrusive-DDS-Recorder.git
       mkdir Non-Intrusive-DDS-Recorder/build
       cd Non-Intrusive-DDS-Recorder/build
       cmake .. -DCMAKE_INSTALL_PREFIX=~/NI-DDSRecorder/install -DCMAKE_PREFIX_PATH=~/NI-DDSRecorder/install
       cmake --build . --target install

The branches of the dependencies that a given version of |eddsrecorder| is known to build with are listed in its
``ni_ddsrecorder.repos`` file.

.. _installation_manual_linux_sources_cmake_global:

Global installation
===================

To install system-wide instead, remove the ``CMAKE_INSTALL_PREFIX`` and ``CMAKE_PREFIX_PATH`` flags from every
configuration step, keeping ``-DBUILD_SHARED_LIBS=ON`` for ``foonathan_memory_vendor``.
Everything then goes to ``/usr/local``.

.. note::

    Installing into system directories needs administrator permissions:

    .. code-block:: bash

        sudo cmake --build . --target install

.. _installation_manual_linux_sources_cmake_run:

Run the application
===================

The loader has to find the |efastdds| and |efastcdr| libraries where they were installed.
For a global installation that is ``/usr/local/lib``, which most distributions already search; run
``sudo ldconfig`` once after installing.
For a local installation, add the directories to the environment, either in every new shell or permanently in your
``~/.bashrc``:

.. code-block:: bash

    export LD_LIBRARY_PATH="$HOME/NI-DDSRecorder/install/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
    export PATH="$HOME/NI-DDSRecorder/install/bin:$PATH"

Then check the installation with ``ni_ddsrecorder -help``.
