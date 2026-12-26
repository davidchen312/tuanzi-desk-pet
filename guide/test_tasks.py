import json
import unittest
from unittest.mock import patch
from .tasks import Action,local_plan,public_url,decision,prompt,url_for
from .engine import GuideError,Label
from .runner import video_url

class Tasks(unittest.TestCase):
    def setUp(self):
        self.apps={'test app':('/dummy','org.example.app')}
        self.items=[Label(1,'Preview',(.1,.1,.1,.1)),Label(2,'Send',(.2,.2,.1,.1))]

    def test_chain(self):
        self.assertEqual(local_plan('Open Test App then click Preview and scroll down',self.apps),
                         [Action('app','test app'),Action('click','Preview'),Action('scroll','down')])
        self.assertEqual(local_plan('type "draft" in Test App',self.apps),[Action('type','draft','test app')])
        with self.assertRaises(GuideError):local_plan(' then '.join(['click Next']*11),self.apps)

    def test_web(self):
        for v in ['file:///tmp','javascript:alert(1)','http://x.com','https://localhost/','https://u:p@x.com','socket.local','http://192.168.1.1']:
            self.assertIsNone(public_url(v))
        self.assertEqual(public_url('example.com'),'https://example.com')
        self.assertIn('NASA+Artemis',url_for(local_plan('play NASA Artemis on YouTube',self.apps)[0]))

    def test_planner(self):
        def decide(kind,value):
            return decision(json.dumps(dict(kind=kind,value=value)),'show preview',self.apps,self.items)
        self.assertEqual(decide('click','Preview'),Action('click','Preview'))
        for kind,v in [('shell','ls'),('web','https://example.com'),('click','Send'),('type','anything'),('click','Missing'),('app','Missing'),('search','private')]:
            with self.assertRaises(GuideError):decide(kind,v)
        self.assertNotIn('"Send"',prompt('show preview',[],'Test App',self.items))

    @patch('urllib.request.urlopen',side_effect=TimeoutError)
    def test_fallback(self,opener):
        self.assertEqual(video_url('https://www.youtube.com/results?search_query=NASA'),'https://www.youtube.com/results?search_query=NASA')
