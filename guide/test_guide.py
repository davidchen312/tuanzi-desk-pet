"""Network-free tests. Run with .venv/bin/python -m unittest guide.test_guide."""
import json
import threading
import unittest
from unittest.mock import patch
from .engine import (GuideError,Label,offline,shareable,pressable,parse_answer,
                     describe_local,parse_explanation,prompt,recheck,intentions)
from .providers import generate

def option(i,txt,x=.05,quality=1):
    return Label(i,txt,(x,.2,.15,.1),quality)

class Grounding(unittest.TestCase):
    def setUp(self):
        self.visible=[option(6,'少冰',.65),option(4,'珍珠奶茶'),option(2,'无糖',.37)]
    def test_drink_order(self):
        for ask in ['Bubble tea without sugar and light ice','珍珠奶茶，少冰，无糖']:
            self.assertEqual([i.id for i,d in offline(ask,self.visible,True)],[4,2,6])
    def test_conflict(self):
        with self.assertRaises(GuideError): intentions('no ice and less ice')
    def test_no_missing_steps(self):
        with self.assertRaises(GuideError): offline('bubble tea half sugar',self.visible,True)
    def test_repeat(self):
        with self.assertRaises(GuideError): offline('Search',[option(1,'Search'),option(2,'Search')])
    def test_literal(self):
        self.assertEqual(offline('Find Matcha',[option(3,'Matcha')])[0][0].id,3)
    def test_coordinates(self):
        self.assertEqual(self.visible[1].point((-1000,50,800,400)),[-900,150])
    def test_changed(self):
        for changed in [option(2,'全糖',.37),option(2,'无糖',.54),option(2,'无糖',.37,.1)]:
            with self.assertRaises(GuideError):
                recheck(self.visible[-1],[changed],(0,0,640,320))
    def test_id_changes(self):
        self.assertEqual(recheck(self.visible[-1],[option(1,'无糖',.37)],(0,0,640,320)).id,1)
    def test_shareable(self):
        for s in ('123456','a@example.org','Password','API key','https://example.org','验证码','•'*6):
            self.assertFalse(shareable(s))
        self.assertTrue(shareable('半糖'))
    def test_suggest_only(self):
        for s in ['Delete','Save as','Confirm','Pay now','下单','发送','Sign in','立即购买','Share']:
            self.assertFalse(pressable(s))
    def test_response(self):
        ids=[i.id for i,d in parse_answer('{"ids":[2,6],"explanation":"no sugar and less ice"}', self.visible)]
        self.assertEqual(ids,[2,6])
    def test_invalid_selection(self):
        for ids in [[5],[2,2],[True],[2.0],[{}],[],["2"],"select"]:
            with self.assertRaises(GuideError):
                parse_answer(json.dumps(dict(ids=ids,explanation='')),self.visible)
        with self.assertRaises(GuideError):
            parse_answer('{"ids":[2],"explanation":"ok","command":"edit"}',self.visible)
    def test_no_executable_explanation(self):
        self.assertEqual(parse_explanation('{"ids":[],"explanation":"hello"}'),'hello')
        with self.assertRaises(GuideError):
            parse_explanation('{"ids":[2],"explanation":"hello"}')
        self.assertIn('Less ice',describe_local(self.visible))
    def test_no_geometry(self):
        body=json.loads(prompt('tea',self.visible).split('\n')[-1])
        self.assertEqual(body,{'goal':'tea','labels':{'6':'少冰','4':'珍珠奶茶','2':'无糖'}})

class Connections(unittest.TestCase):
    @patch('guide.providers.request')
    def test_claude(self,req):
        req.return_value={'content':[{'type':'text','text':'hello'}]}
        self.assertEqual(generate('claude','model','test','abc',threading.Event()),'hello')
    @patch('guide.providers.request')
    def test_gemini(self,req):
        req.return_value={'steps':[{'type':'model_output','content':[{'type':'text','text':'hello'}]}]}
        self.assertEqual(generate('gemini','model','test','abc',threading.Event()),'hello')
        self.assertFalse(req.call_args.args[1]['store'])
    @patch('guide.providers.request')
    def test_ollama(self,req):
        for loc in ['cloud','local']:
            with patch('guide.providers.installed',return_value={'m':loc}):
                req.return_value={'message':{'content':'hello'}}
                self.assertEqual(generate('ollama','m','','abc',threading.Event()),'hello')
                self.assertEqual('format' in req.call_args.args[1],loc=='local')
    @patch('guide.providers.request')
    def test_cancelled(self,req):
        cancel=threading.Event()
        cancel.set()
        with self.assertRaises(GuideError):
            generate('gemini','model','key','abc',cancel)
        req.assert_not_called()

if __name__=='__main__':
    unittest.main()
