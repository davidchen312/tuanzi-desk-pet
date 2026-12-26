"""Standalone hackathon edition of Tuanzi 2.8.12. Keeps the original profile untouched."""
from pathlib import Path
import os
import sys
import tempfile

scratch=None
if '--guide-test' in sys.argv:
    scratch=tempfile.TemporaryDirectory(prefix='guide-smoke-')
    data=Path(scratch.name)
    os.environ['DESKCAT_NO_NET']='1'
else:
    data=Path.home()/'Library/Application Support/Tuanzi Guide'
os.environ['DESKCAT_DATA']=str(data)
os.environ['TUANZI_GUIDE']='1'
if not getattr(sys,'frozen',False):
    local_plugins=Path(__file__).resolve().parent/'build/plugins'
    if local_plugins.is_dir():
        os.environ['QT_PLUGIN_PATH']=str(local_plugins)
import pet_mac
pet_mac.main()
