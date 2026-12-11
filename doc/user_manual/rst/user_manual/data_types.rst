.. include:: ../exports/alias.include
.. include:: ../exports/roles.include

.. _user_manual_data_types:

####################
Supported data types
####################

This section describes the IDL constructs that |eddsrecorder| supports and how each of them maps to the tables it
creates.

.. note::

    All of this applies to the per-topic tables of ``-queryable`` only, since they are the ones that deserialize the
    samples into columns.
    ``Messages`` stores every sample as a raw :term:`CDR` payload whatever its data type; see
    :ref:`user_manual_monitor_schema`.

.. _user_manual_data_types_basic_types:

***********
Basic types
***********

Each basic type member of a data type becomes a column of the topic table, with the same name and one of the three
SQLite storage classes.

.. list-table:: IDL to SQLite type mapping (basic types)
    :header-rows: 1
    :widths: 30 20 50

    *   - IDL basic type
        - SQL column type
        - Notes

    *   - ``boolean``
        - ``INTEGER``
        - Stored as ``0`` or ``1``.

    *   - ``octet``, ``int8``, ``uint8``
        - ``INTEGER``
        -

    *   - ``short``, ``unsigned short``
        - ``INTEGER``
        -

    *   - ``long``, ``unsigned long``
        - ``INTEGER``
        -

    *   - ``long long``, |br|
          ``unsigned long long``
        - ``INTEGER``
        -

    *   - ``char``, ``wchar``
        - ``INTEGER``
        - Stored as the character code. |br|
          ``char(ch)`` turns it back into text.

    *   - ``float``, ``double``
        - ``REAL``
        -

    *   - ``string``
        - ``TEXT``
        -

    *   - ``enum``
        - ``INTEGER``
        - Stored as the numeric value of |br|
          the enumerator, not its name.

The column type does not record the original IDL type, but ``Types.idl`` does, so check it when you need to know the
width of a value or whether it is signed.

.. _user_manual_data_types_unsupported:

Unsupported types
=================

The following IDL types have no column representation in this release:

* ``long double``
* ``wstring``
* maps, bitsets and bitmasks

If a data type uses any of them, its topic gets no table and the console says which member caused it.
The samples are still recorded as :term:`CDR` in ``Messages``.

.. _user_manual_data_types_sequences_arrays:

********************
Sequences and arrays
********************

A SQL row cannot hold a variable number of values, so every sequence or array member gets an auxiliary table of its
own, with one row per element.
The table is named after the main table of the topic and the member, for example ``Data_Foo_myArray``, and
``DataTables`` records the name under the member path.

Each auxiliary table has these columns:

* ``writer_guid`` and ``sequence_number``, the same key as the main table, identifying the sample the element belongs
  to.
* One index column per dimension, named ``index_0``, ``index_1``, ... ``index_N``.
  An array declared ``long m[4][3]`` therefore gets ``index_0`` and ``index_1``, while a sequence always gets a single
  ``index_0``.
* ``value``, holding the element when it is a basic type or a string, typed according to
  :ref:`the basic type mapping <user_manual_data_types_basic_types>`.
  When the element is a structure, its members are flattened into columns instead, following the same rules as
  the main table.

A collection whose elements are collections, or structures that contain a collection, cannot be represented this
way, and the topic gets no table.

Example
=======

Consider a ``Foo`` topic with the following data type:

.. code-block:: idl

    struct Foo_Type {
        long myId;
        long myArray[10];
    };

|eddsrecorder| generates the following tables:

.. list-table::
    :header-rows: 1

    *   - ``Data_Foo``
        - ``Data_Foo_myArray``

    *   - ``writer_guid`` |br|
          ``sequence_number`` |br|
          ``myId``
        - ``writer_guid`` |br|
          ``sequence_number`` |br|
          ``index_0`` |br|
          ``value``

Each ``Foo`` sample produces one row in ``Data_Foo`` and ten rows in ``Data_Foo_myArray``, with ``index_0`` running
from ``0`` to ``9``.
Both tables carry the same key, so the values of ``myArray`` for a given sample are read by filtering on it:

.. code-block:: sql

    SELECT e.index_0, e.value
      FROM Data_Foo_myArray e
     WHERE e.writer_guid = :guid AND e.sequence_number = :seq
     ORDER BY e.index_0;

.. _user_manual_data_types_internal_structures:

*****************
Nested structures
*****************

A nested structure is flattened into the table of the structure that contains it.
Each of its members becomes a column named after the member that holds the structure, followed by the member name:

.. code-block:: text

    <MemberName>_<FieldName>

The prefixes add up, so a member nested two levels deep becomes ``<OuterMember>_<InnerMember>_<FieldName>``.
A sequence or array inside a nested structure follows the same rule: its auxiliary table is named
``Data_<TopicName>_<MemberName>_<FieldName>``.

Example
=======

Consider the following IDL:

.. code-block:: idl

    struct MyInnerStruct {
        long counter;
        string message;
    };

    struct MyStruct {
        long id;
        MyInnerStruct myIS;
    }; /* This is the type we will use for the topic */

|eddsrecorder| creates these columns in the topic table:

.. list-table:: Nested structure example: topic table columns
    :header-rows: 1

    *   - Column
        - Column type

    *   - ``writer_guid``
        - ``TEXT``

    *   - ``sequence_number``
        - ``INTEGER``

    *   - ``id``
        - ``INTEGER``

    *   - ``myIS_counter``
        - ``INTEGER``

    *   - ``myIS_message``
        - ``TEXT``

.. _user_manual_data_types_unions:

******
Unions
******

A union is flattened like a nested structure: each of its branches becomes a column named after the member that holds
the union, followed by the branch name:

.. code-block:: text

    <MemberName>_<BranchName>

It also gets a discriminator column:

.. code-block:: text

    <MemberName>_discriminator

The discriminator holds the value that selected the branch of each sample, so it tells you which of the other columns
holds data.
The columns of the branches that were not selected are ``NULL``.

Example
=======

Consider the following IDL:

.. code-block:: idl

    union MyUnion switch (long /* discriminator type */) {
        case 1:
            long counter;
        case 2:
            string message;
    };

    struct MyStruct {
        long id;
        MyUnion myU;
    }; /* This is the type we will use for the topic */

|eddsrecorder| creates these columns in the topic table:

.. list-table:: Union example: topic table columns
    :header-rows: 1

    *   - Column
        - Column type

    *   - ``writer_guid``
        - ``TEXT``

    *   - ``sequence_number``
        - ``INTEGER``

    *   - ``id``
        - ``INTEGER``

    *   - ``myU_discriminator``
        - ``INTEGER``

    *   - ``myU_counter``
        - ``INTEGER``

    *   - ``myU_message``
        - ``TEXT``

A sample carrying ``counter`` is stored with ``myU_discriminator`` set to ``1``, ``myU_counter`` set to the value, and
``myU_message`` set to ``NULL``.
To select only the samples that used a given branch, filter on the discriminator:

.. code-block:: sql

    SELECT sequence_number, myU_counter FROM Data_MyTopic WHERE myU_discriminator = 1;

.. warning::

    The IDL parser drops the dimensions of an array declared inline in a union branch: ``case 1: float values[10];``
    is read as a single ``float``, with no error.
    Declare the array through a ``typedef`` instead, as in ``typedef float FloatArray[10];`` followed by
    ``case 1: FloatArray values;``.
