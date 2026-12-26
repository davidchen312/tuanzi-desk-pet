import unittest
from . import commands as c
from .engine import GuideError,Label

class Commands(unittest.TestCase):
    def test_timer(self):
        for goal,seconds in [('start a timer for 3 mins',180),('set a 30-second timer',30),('timer for 2 hours',7200),('45s',45)]:
            self.assertEqual(c.duration(goal),seconds)
        for goal in ['start a timer for 0 mins','24 hour timer','restart my last timer']:
            with self.assertRaises(GuideError):
                c.duration(goal)

    def test_target(self):
        w=dict(owner='Clock',bundle='com.apple.clock')
        f=dict(owner='Finder',bundle='com.apple.finder')
        for g in ['click Stopwatch in Clock','Switch to the Stopwatch tab in Clock','click Stopwatch']:
            self.assertEqual(c.target(g,[f,w]),(w,'stopwatch'))
        self.assertEqual(c.target('click Home',[f,w]),(f,'home'))
        with self.assertRaises(GuideError):
            c.target('click Stopwatch in Clock',[f])

    def test_safety(self):
        for title in ['Send','Pay','Delete','Restart','Allow','Install']:
            self.assertFalse(c.automatic(title))
        self.assertFalse(c.wants_press('Find Stopwatch'))
        self.assertTrue(c.wants_press('click Stopwatch in Clock'))
        self.assertIsNone(c.launch_target('open a shell'))
        self.assertEqual(c.launch_target('open Clock'),'com.apple.clock')
        it=Label(1,'play',(0,0,.2,.2))
        with self.assertRaises(GuideError):
            c.exact('play',[it,it])
