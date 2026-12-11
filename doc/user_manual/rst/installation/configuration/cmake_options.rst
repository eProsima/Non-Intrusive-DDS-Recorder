.. include:: ../../exports/alias.include
.. include:: ../../exports/roles.include

.. _installation_manual_cmake_options:

#############
CMake options
#############

These are the CMake options |eddsrecorder| understands.
Pass them with ``-D<option>=<value>`` when configuring with CMake, or after ``--cmake-args`` when building with
colcon.

.. list-table::
    :header-rows: 1
    :widths: 24 46 16 14

    *   - Option
        - Description
        - Possible values
        - Default

    *   - ``CMAKE_BUILD_TYPE``
        - Build configuration.
        - ``Release`` |br|
          ``Debug`` |br|
          ``RelWithDebInfo`` |br|
          ``MinSizeRel``
        - ``Release``

    *   - ``MCAP_SUPPORT``
        - Whether to build the :term:`MCAP` output. |br|
          ``AUTO`` builds it when the LZ4 and Zstandard |br|
          development files are found, ``ON`` fails the |br|
          configuration when they are not, and ``OFF`` |br|
          never looks for them. |br|
          See :ref:`user_manual_mcap_output_build`.
        - ``AUTO`` |br|
          ``ON`` |br|
          ``OFF``
        - ``AUTO``

    *   - ``WINPCAP_ROOT``
        - Windows only, and required there. |br|
          Folder of the *Npcap SDK*, holding its |br|
          ``Include`` and ``Lib`` subfolders.
        - Path
        -

    *   - ``BOOST_ROOT``
        - Folder where Boost is installed, when CMake |br|
          cannot find it on its own. On Windows the |br|
          ``BOOST_LIBRARYDIR`` environment variable |br|
          names the folder holding its libraries.
        - Path
        -

    *   - ``BUILD_DOCUMENTATION``
        - Build this documentation with Sphinx. |br|
          Together with ``BUILD_TESTING``, it also |br|
          registers the documentation tests in CTest.
        - ``ON`` |br|
          ``OFF``
        - ``OFF``

    *   - ``EPROSIMA_INSTALLER``
        - Prepare a build for the Windows binary |br|
          installer: it downloads the Visual C++ |br|
          redistributables, installs the Boost DLLs |br|
          and sets ``BUILD_DOCUMENTATION`` and |br|
          ``EPROSIMA_BUILD`` to ``ON``.
        - ``ON`` |br|
          ``OFF``
        - ``OFF``

    *   - ``EPROSIMA_BUILD``
        - Internal eProsima build. On Windows it |br|
          reads the Boost libraries from a |br|
          per-architecture subfolder of |br|
          ``BOOST_LIBRARYDIR``.
        - ``ON`` |br|
          ``OFF``
        - ``OFF``
