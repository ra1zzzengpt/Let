import datetime as dt
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'config/hypr/material'))
import widgets as w
import widget_feeds as f

class FeedsTest(unittest.TestCase):
    def test_activity_levels_are_not_commit_counts(self):
        data=f.activity({'2026-12-10':4,'2026-12-11':1,'2026-12-12':3,'2026-12-14':4,'bad':2},dt.date(2026,12,13))
        self.assertEqual(data['streak'],3)
        self.assertEqual(data['active_days'],3)
        self.assertEqual(data['observed_days'],3)
        self.assertNotIn('2026-12-14',data['days'])
    def test_network_first_sample_reset_and_interface_change(self):
        self.assertEqual(f.rates(None,{'a':(1,2)},5),(None,None))
        self.assertEqual(f.rates({'a':(100,200),'old':(99,99)},{'a':(200,100),'new':(9999,9999)},10),(10,0))
    def test_sync_deduplicates_and_shutdown_drops_results(self):
        changed=[];feed=f.Feeds(lambda *args:None,lambda:changed.append(True))
        with patch.object(f.threading,'Thread') as thread:
            feed.sync({'server','server_network','server_containers'})
            feed.sync({'server'})
            self.assertEqual(thread.call_count,1)
        feed.publish('server',{'cpu':{}})
        self.assertEqual(changed,[True])
        feed.stop();feed.publish('server',{'error':'late'})
        self.assertEqual(changed,[True])
        self.assertNotIn('error',feed.data['server'])
    def test_commit_feed_only_runs_for_activity_widget(self):
        feed=f.Feeds(lambda *args:None,lambda:None)
        with patch.object(f.threading,'Thread') as thread:
            feed.sync({'github_streak'})
            self.assertEqual(thread.call_count,1)
            feed.sync({'github_activity'})
            self.assertEqual(thread.call_count,2)
            self.assertEqual(thread.call_args.kwargs['args'],('commits',))

    def test_none_nan_and_negative_remain_unknown(self):
        for value in (None,float('nan'),float('inf'),-1,True,'bad'):
            self.assertIsNone(f.number(value))
        self.assertEqual(f.number(0),0)
    def test_all_information_widgets_render_transparently(self):
        today=dt.date.today()
        days={(today-dt.timedelta(days=i)).isoformat():i%5 for i in range(150)}
        data={'apps':{'apps':[('Editor',1800)],'bars':[1800]+[0]*23,'total':1800,'enabled':True},
              'github':{**f.activity(days),'username':'preview'},
              'commits':{'username':'preview','rows':[{'title':'A long commit subject ' * 8,'repo':'example/project','sha':'abcdef0','date':'2026-12-14'} for _ in range(5)]},
              'server':{'label':'Test server','host':{'uptime_seconds':123456},'cpu':{'percent':21},'memory':{'percent':61},
                        'disk':{'filesystems':[{'mount':'/','percent':40}]},'network':{'rx_bytes_per_second':1234},
                        'docker':{'available':True,'running':2,'containers':[{'name':'web','state':'running'}]}},
              'network':{'rx':1234,'tx':50,'history':{'rx':[None,50,1234],'tx':[None,0,50]}},'uptime':{'seconds':123456}}
        app=types.SimpleNamespace(colors=w.palettes.PALETTES['sage'],feeds=types.SimpleNamespace(data=data))
        view=object.__new__(w.Surface);view.app=app
        for kind in [*f.FAMILIES,'calendar']:
            _,width,height=w.layouts.SPECS[kind]
            for scale in (.7,2):
                for feeds in (data,{}):
                    app.feeds.data=feeds
                    image=w.cairo.ImageSurface(w.cairo.FORMAT_ARGB32,int(width*scale),int(height*scale))
                    cr=w.cairo.Context(image);cr.scale(scale,scale)
                    view.draw_information(cr,width,height,kind)
                    image.flush();pixels=bytes(image.get_data())
                    self.assertEqual(pixels[:4],b'\0'*4,kind)
                    self.assertNotEqual(pixels,b'\0'*len(pixels),kind)

if __name__=='__main__':unittest.main()
