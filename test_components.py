import hashlib
from io import BytesIO
from pathlib import Path
import tempfile
from threading import Event
import unittest
from unittest.mock import patch
import zipfile

import components as c

class ComponentTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)

    def test_refuse_corrupt_package(self):
        response=BytesIO(b'corrupt')
        response.headers={}
        with patch.object(c,'urlopen',return_value=response), self.assertRaises(ValueError):
            c.download('url',hashlib.sha256(b'valid').hexdigest(),self.root/'part',lambda x:None,Event())

    def test_cancel(self):
        response=BytesIO(b'test')
        response.headers={}
        stop=Event()
        stop.set()
        with patch.object(c,'urlopen',return_value=response), self.assertRaises(InterruptedError):
            c.download('url','',self.root/'part',lambda x:None,stop)

    def test_refuse_parent_path(self):
        archive=self.root/'test.zip'
        with zipfile.ZipFile(archive,'w') as f:f.writestr('../outside','no')
        with self.assertRaises(ValueError):c.unpack(archive,self.root/'app',Event())
        self.assertFalse((self.root/'outside').exists())

    def test_model_download_uses_local_server(self):
        with patch.object(c.vision,'server'),patch.object(c.vision,'ready') as ready,patch.object(c.http.client,'HTTPConnection') as connect:
            response=connect.return_value.getresponse.return_value
            response.status=200
            response.__iter__.return_value=[b'{"status":"success"}']
            c.pull(lambda x:None,Event())
            self.assertEqual(connect.call_args.args,('127.0.0.1',11439))
            ready.assert_called_once()
