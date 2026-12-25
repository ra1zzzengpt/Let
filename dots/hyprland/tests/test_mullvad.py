import sys
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'config/waybar'))
import mullvad_status as m

class MullvadTest(unittest.TestCase):
    def test_states_are_never_mistaken_for_connected(self):
        for state in ('connecting','disconnecting','error','unknown'):
            result=m.render({'state':state})
            self.assertNotEqual(result['class'],'connected')
            self.assertNotIn('',result['text'])
        self.assertEqual(m.render({'state':'disconnected'})['text'],'')
        self.assertEqual(m.render({'state':'disconnected','details':{'locked_down':True}})['class'],'blocked')
        self.assertEqual(m.render({'state':'connected','details':{'location':{'country':'Sweden'}}})['text'],'  Sweden')
    def test_warning_prefix_and_country_list(self):
        with patch.object(m,'run',return_value='Warning: account revoked\n{"state":"error"}\n'):
            self.assertEqual(m.status()['state'],'error')
        with patch.object(m,'run',return_value='Sweden (se)\n\tStockholm (sto)\nGermany (de)\n'):
            self.assertEqual(m.countries(),[('de','Germany'),('se','Sweden')])
    def test_country_actions_are_validated(self):
        with patch.object(m,'run') as run:
            m.action('country','se')
            self.assertEqual([c.args for c in run.call_args_list],[('relay','set','location','se'),('connect',)])
            with self.assertRaises(ValueError):m.action('country','se;exit')
            with self.assertRaises(ValueError):m.action('login')

class PopupStateTest(unittest.TestCase):
    def test_primary_action_matches_state(self):
        from vpn_popup import presentation
        for state,action in [('connected','disconnect'),('disconnected','connect'),('connecting','disconnect'),('disconnecting',None),('error','connect')]:
            self.assertEqual(presentation({'state':state})['action'],action)
        self.assertEqual(presentation({'state':'disconnected','details':{'locked_down':True}})['status'],'Internet blocked')
        view=presentation({'state':'connected','details':{'location':{'country':'Sweden','city':'Stockholm','hostname':'se-sto-wg-001'},'endpoint':{'tunnel_type':'wireguard'}}})
        self.assertEqual((view['title'],view['detail']),('Sweden','Stockholm'))
        self.assertEqual((view['relay'],view['protocol']),('se-sto-wg-001','WireGuard'))
        disconnected=presentation({'state':'disconnected','details':{'location':{'hostname':'se-sto-wg-001'},'endpoint':{'tunnel_type':'wireguard'}}})
        self.assertEqual((disconnected['relay'],disconnected['protocol']),('',''))

    def test_popup_uses_original_icon_without_pillow(self):
        import tempfile
        import cairo
        import palettes
        from vpn_popup import _tinted_surface
        with tempfile.TemporaryDirectory() as tmp, patch.dict(sys.modules, {'PIL': None}):
            path = Path(tmp) / 'logo.png'
            cairo.ImageSurface(cairo.FORMAT_ARGB32, 32, 32).write_to_png(str(path))
            surface = _tinted_surface(palettes.PALETTES['mono'], True, 96, path)
            self.assertEqual(surface.get_width(), 32)

    def test_mullvad_stage_and_icon_recolor_follow_palette(self):
        import tempfile
        import cairo
        try:
            from PIL import Image
        except ModuleNotFoundError:
            self.skipTest("Pillow unavailable; original PNG fallback tested separately")
        import palettes
        from vpn_popup import draw_mullvad_stage, tint_mullvad_image
        with tempfile.TemporaryDirectory() as tmp:
            sample=Path(tmp)/'mullvad.png'
            img=Image.new('RGBA',(64,64),(0,0,0,0))
            for y in range(64):
                for x in range(64):
                    if (x-32)**2+(y-32)**2<=28**2:
                        img.putpixel((x,y),(25,46,69,255) if y<16 else ((255,221,51,255) if y<34 else (200,137,45,255)))
            img.save(sample)
            tinted_ocean=tint_mullvad_image(sample,palettes.PALETTES['ocean'],active=True,pixel_size=64)
            tinted_burgundy=tint_mullvad_image(sample,palettes.PALETTES['burgundy'],active=True,pixel_size=64)
            self.assertNotEqual(tinted_ocean.tobytes(),tinted_burgundy.tobytes())
            self.assertEqual(tinted_ocean.getpixel((0,0))[3],0)

            renders={}
            for name in ('mono','ocean','burgundy','forest'):
                for state in ('connected','disconnected','connecting','error'):
                    surface=cairo.ImageSurface(cairo.FORMAT_ARGB32,316,134)
                    cr=cairo.Context(surface)
                    draw_mullvad_stage(cr,316,134,palettes.PALETTES[name],state=state,locked_down=(state=='disconnected'),phase=0.6,icon_path=sample)
                    raw=bytes(surface.get_data())
                    self.assertTrue(any(raw))
                    renders[(name,state)]=raw
            self.assertNotEqual(renders[('mono','connected')],renders[('burgundy','connected')])
            self.assertNotEqual(renders[('ocean','connected')],renders[('ocean','disconnected')])

if __name__=='__main__':unittest.main()
