/****************************************************************************
** Meta object code from reading C++ file 'ioconstraintdialog.h'
**
** Created by: The Qt Meta Object Compiler version 67 (Qt 5.12.0)
**
** WARNING! All changes made in this file will be lost!
*****************************************************************************/

#include "../../ioconstraintdialog.h"
#include <QtCore/qbytearray.h>
#include <QtCore/qmetatype.h>
#if !defined(Q_MOC_OUTPUT_REVISION)
#error "The header file 'ioconstraintdialog.h' doesn't include <QObject>."
#elif Q_MOC_OUTPUT_REVISION != 67
#error "This file was generated using the moc from 5.12.0. It"
#error "cannot be used with the include files from this version of Qt."
#error "(The moc has changed too much.)"
#endif

QT_BEGIN_MOC_NAMESPACE
QT_WARNING_PUSH
QT_WARNING_DISABLE_DEPRECATED
struct qt_meta_stringdata_IOConstraintDialog_t {
    QByteArrayData data[9];
    char stringdata0[140];
};
#define QT_MOC_LITERAL(idx, ofs, len) \
    Q_STATIC_BYTE_ARRAY_DATA_HEADER_INITIALIZER_WITH_OFFSET(len, \
    qptrdiff(offsetof(qt_meta_stringdata_IOConstraintDialog_t, stringdata0) + ofs \
        - idx * sizeof(QByteArrayData)) \
    )
static const qt_meta_stringdata_IOConstraintDialog_t qt_meta_stringdata_IOConstraintDialog = {
    {
QT_MOC_LITERAL(0, 0, 18), // "IOConstraintDialog"
QT_MOC_LITERAL(1, 19, 16), // "onAutoAssignGPIO"
QT_MOC_LITERAL(2, 36, 0), // ""
QT_MOC_LITERAL(3, 37, 18), // "onClearAssignments"
QT_MOC_LITERAL(4, 56, 15), // "onGenerateFiles"
QT_MOC_LITERAL(5, 72, 24), // "onSignalSelectionChanged"
QT_MOC_LITERAL(6, 97, 18), // "onGPIOIndexChanged"
QT_MOC_LITERAL(7, 116, 5), // "index"
QT_MOC_LITERAL(8, 122, 17) // "onLocationChanged"

    },
    "IOConstraintDialog\0onAutoAssignGPIO\0"
    "\0onClearAssignments\0onGenerateFiles\0"
    "onSignalSelectionChanged\0onGPIOIndexChanged\0"
    "index\0onLocationChanged"
};
#undef QT_MOC_LITERAL

static const uint qt_meta_data_IOConstraintDialog[] = {

 // content:
       8,       // revision
       0,       // classname
       0,    0, // classinfo
       6,   14, // methods
       0,    0, // properties
       0,    0, // enums/sets
       0,    0, // constructors
       0,       // flags
       0,       // signalCount

 // slots: name, argc, parameters, tag, flags
       1,    0,   44,    2, 0x08 /* Private */,
       3,    0,   45,    2, 0x08 /* Private */,
       4,    0,   46,    2, 0x08 /* Private */,
       5,    0,   47,    2, 0x08 /* Private */,
       6,    1,   48,    2, 0x08 /* Private */,
       8,    0,   51,    2, 0x08 /* Private */,

 // slots: parameters
    QMetaType::Void,
    QMetaType::Void,
    QMetaType::Void,
    QMetaType::Void,
    QMetaType::Void, QMetaType::Int,    7,
    QMetaType::Void,

       0        // eod
};

void IOConstraintDialog::qt_static_metacall(QObject *_o, QMetaObject::Call _c, int _id, void **_a)
{
    if (_c == QMetaObject::InvokeMetaMethod) {
        IOConstraintDialog *_t = static_cast<IOConstraintDialog *>(_o);
        Q_UNUSED(_t)
        switch (_id) {
        case 0: _t->onAutoAssignGPIO(); break;
        case 1: _t->onClearAssignments(); break;
        case 2: _t->onGenerateFiles(); break;
        case 3: _t->onSignalSelectionChanged(); break;
        case 4: _t->onGPIOIndexChanged((*reinterpret_cast< int(*)>(_a[1]))); break;
        case 5: _t->onLocationChanged(); break;
        default: ;
        }
    }
}

QT_INIT_METAOBJECT const QMetaObject IOConstraintDialog::staticMetaObject = { {
    &QDialog::staticMetaObject,
    qt_meta_stringdata_IOConstraintDialog.data,
    qt_meta_data_IOConstraintDialog,
    qt_static_metacall,
    nullptr,
    nullptr
} };


const QMetaObject *IOConstraintDialog::metaObject() const
{
    return QObject::d_ptr->metaObject ? QObject::d_ptr->dynamicMetaObject() : &staticMetaObject;
}

void *IOConstraintDialog::qt_metacast(const char *_clname)
{
    if (!_clname) return nullptr;
    if (!strcmp(_clname, qt_meta_stringdata_IOConstraintDialog.stringdata0))
        return static_cast<void*>(this);
    return QDialog::qt_metacast(_clname);
}

int IOConstraintDialog::qt_metacall(QMetaObject::Call _c, int _id, void **_a)
{
    _id = QDialog::qt_metacall(_c, _id, _a);
    if (_id < 0)
        return _id;
    if (_c == QMetaObject::InvokeMetaMethod) {
        if (_id < 6)
            qt_static_metacall(this, _c, _id, _a);
        _id -= 6;
    } else if (_c == QMetaObject::RegisterMethodArgumentMetaType) {
        if (_id < 6)
            *reinterpret_cast<int*>(_a[0]) = -1;
        _id -= 6;
    }
    return _id;
}
QT_WARNING_POP
QT_END_MOC_NAMESPACE
