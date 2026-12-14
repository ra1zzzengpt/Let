"""An application-scoped BlueZ pairing agent; never becomes the default agent."""
import threading
from gi.repository import Gio, GLib
import bluetooth_status as bt

METHODS = {
    'Release': [], 'Cancel': [],
    'RequestPinCode': [('o', 'in'), ('s', 'out')],
    'DisplayPinCode': [('o', 'in'), ('s', 'in')],
    'RequestPasskey': [('o', 'in'), ('u', 'out')],
    'DisplayPasskey': [('o', 'in'), ('u', 'in'), ('q', 'in')],
    'RequestConfirmation': [('o', 'in'), ('u', 'in')],
    'RequestAuthorization': [('o', 'in')],
    'AuthorizeService': [('o', 'in'), ('s', 'in')],
}
XML = '<node><interface name="org.bluez.Agent1">' + ''.join(
    '<method name="' + name + '">' + ''.join(f'<arg type="{kind}" direction="{direction}"/>' for kind, direction in args) + '</method>'
    for name, args in METHODS.items()) + '</interface></node>'


class Agent:
    path = '/local/homelet/BluetoothAgent'

    def __init__(self, prompt, changed):
        self.prompt, self.changed = prompt, changed
        self.alive = True
        self.ready = False
        self.target = None
        self.pending = None
        self.connection = None
        self.registration = None
        def setup():
            try:
                connection = bt.bus()
                owner = connection.call_sync('org.freedesktop.DBus', '/org/freedesktop/DBus', 'org.freedesktop.DBus', 'GetNameOwner',
                                             GLib.Variant('(s)', ('org.bluez',)), GLib.VariantType.new('(s)'), Gio.DBusCallFlags.NONE, 4000, None).unpack()[0]
                GLib.idle_add(self.register, connection, owner)
            except GLib.Error:
                GLib.idle_add(self.changed, 'Pairing agent unavailable. Check the Bluetooth service.')
        threading.Thread(target=setup, daemon=True).start()

    def register(self, connection, owner):
        if not self.alive:
            return False
        self.connection, self.owner = connection, owner
        self.registration = connection.register_object(self.path, Gio.DBusNodeInfo.new_for_xml(XML).interfaces[0], self.handle, None, None)
        def registered(bus, result):
            try:
                bus.call_finish(result)
                if self.alive:
                    self.ready = True
                    self.changed('')
                else:
                    self.unregister()
            except GLib.Error:
                if self.alive:
                    self.changed('Pairing agent unavailable. Reopen Bluetooth to retry.')
        connection.call('org.bluez', '/org/bluez', 'org.bluez.AgentManager1', 'RegisterAgent',
                        GLib.Variant('(os)', (self.path, 'KeyboardDisplay')), None, Gio.DBusCallFlags.NONE, 4000, None, registered)
        return False

    def reject(self):
        if self.pending:
            self.pending.return_dbus_error('org.bluez.Error.Rejected', 'Pairing rejected')
            self.pending = None

    def answer(self, method, accepted, value=''):
        if not self.pending:
            return
        if not accepted:
            self.reject()
            return
        if method == 'RequestPinCode':
            if not 1 <= len(value) <= 16:
                raise ValueError('Enter a PIN with 1–16 characters.')
            result = GLib.Variant('(s)', (value,))
        elif method == 'RequestPasskey':
            if not value.isascii() or not value.isdigit() or not 1 <= len(value) <= 6:
                raise ValueError('Enter a numeric code with up to 6 digits.')
            result = GLib.Variant('(u)', (int(value),))
        else:
            result = GLib.Variant('()', ())
        self.pending.return_value(result)
        self.pending = None

    def handle(self, connection, sender, path, interface, method, params, invocation):
        values = params.unpack()
        if sender != self.owner or not self.alive:
            invocation.return_dbus_error('org.bluez.Error.Rejected', 'Unavailable')
            return
        if method in ('Cancel', 'Release'):
            self.reject()
            self.prompt(None, ())
            if method == 'Release':
                self.ready = False
            invocation.return_value(None)
            return
        if not values or values[0] != self.target:
            invocation.return_dbus_error('org.bluez.Error.Rejected', 'No pairing requested for this device')
            return
        if method.startswith('Display'):
            self.prompt(method, values)
            invocation.return_value(None)
            return
        self.reject()
        self.pending = invocation
        self.prompt(method, values)

    def unregister(self):
        if self.connection:
            self.connection.call('org.bluez', '/org/bluez', 'org.bluez.AgentManager1', 'UnregisterAgent',
                                 GLib.Variant('(o)', (self.path,)), None, Gio.DBusCallFlags.NONE, 4000, None, None)

    def close(self):
        self.alive = False
        self.reject()
        if self.connection and self.target:
            self.connection.call('org.bluez', self.target, bt.DEVICE, 'CancelPairing', None, None,
                                 Gio.DBusCallFlags.NONE, 4000, None, None)
        self.unregister()
        if self.connection and self.registration:
            self.connection.unregister_object(self.registration)
