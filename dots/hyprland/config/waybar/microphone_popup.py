"""Input controls follow the default PipeWire source, including hotplug."""
from gi.repository import Gtk
from audio_popup import AudioPanel
from headset_popup import audio_format
from headset_view import DeviceStage
from wifi_popup import label


class MicrophonePanel(AudioPanel):
    def __init__(self, window, box, close, monitor):
        geometry = monitor.get_geometry() if monitor else None
        width, height = (geometry.width, geometry.height) if geometry else (1280, 800)
        box.get_style_context().add_class('headset-panel')
        self.columns = Gtk.Box(spacing=22)
        box.pack_start(self.columns, True, True, 0)
        mixer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.columns.pack_end(mixer, True, True, 0)
        self.size = min(352, width - 540, height - 160)
        self.stage = None
        toolbar = Gtk.Box(spacing=8)
        self.title = label('Microphone', 'battery-estimate')
        toolbar.pack_start(self.title, True, True, 0)
        toolbar.pack_end(close, False, False, 0)
        mixer.pack_start(toolbar, False, False, 0)
        super().__init__(mixer, window.get_application(), compact=True, capture=True)
        self.scroll.set_max_content_height(max(100, min(190, height - 410)))

    def render(self, data):
        super().render(data)
        mic = data['default']
        fifine = bool(mic and mic['fifine'])
        self.title.set_text('FIFINE' if fifine else 'Microphone')
        if mic:
            title = mic['title'].removesuffix(' Analog Stereo').removesuffix(' Mono')
            self.output_title.set_text(title + ' · ' + audio_format(mic['sample_spec']))
        if fifine and self.stage is None:
            self.stage = DeviceStage('am8', 'FIFINE', (.76, .23, .89),
                                     'audio-input-microphone-symbolic', max(240, self.size))
            if self.size < 240:
                # Avoid forcing a wide popup on a portrait display.
                self.columns.set_orientation(Gtk.Orientation.VERTICAL)
            self.columns.pack_start(self.stage, False, False, 0)
            self.stage.show_all()
        if self.stage is not None:
            self.stage.set_visible(fifine)
            if fifine:
                self.stage.view.highlight(int(mic['mute']))
