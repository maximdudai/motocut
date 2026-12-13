"""Hybrid UI regressions. All settings and export destinations are temporary."""
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import interface as ui

class HybridTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=ui.QApplication.instance() or ui.QApplication([])
        cls.app.setStyle('Fusion')
        cls.app.setStyleSheet(ui.STYLE)

    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        env=patch.dict(os.environ,LOCALAPPDATA=tmp.name)
        env.start()
        self.addCleanup(env.stop)
        home=patch.object(Path,'home',return_value=self.root)
        home.start()
        self.addCleanup(home.stop)
        self.w=ui.Window()
        self.w.resize(1366,720)
        self.w.show()
        self.app.processEvents()

    def tearDown(self):
        self.w.busy=False
        self.w.close()
        self.app.processEvents()

    def test_compact_layout(self):
        w=self.w
        self.assertEqual(w.config_scroll.verticalScrollBar().maximum(),0)
        self.assertTrue(w.library.isVisible())
        self.assertTrue(w.opts['ollama'] and w.opts['traffic'])
        self.assertTrue(w.go.isVisible())
        w.resize(980,620)
        self.app.processEvents()
        self.assertFalse(w.library.isVisible())
        w.toggle_library()
        self.assertTrue(w.library.isVisible())

    def test_original_engine_arguments(self):
        w=self.w
        ride=self.root/'ride.insv'
        ride.touch()
        w.info=dict(src=str(ride),duration=90,dual=True,insv=True)
        w.opts.update(road='Frontal',rotation='0,5 s',zoom=25)
        w.marks={22:['Acidente']}
        w.select('Inéditos')
        w.refresh_text()
        with patch.object(ui,'submit') as submit,patch.object(ui.engine,'make') as make,patch.object(ui.engine,'orientation',return_value=False):
            w.export()
            submit.call_args.args[0](lambda text:None)
            args,options=make.call_args
            self.assertEqual(args,(str(ride),w.folder,4,12,0))
            self.assertEqual(options['fresh'],'Inéditos')
            self.assertEqual(options['maximum'],30)
            self.assertEqual(options['rotation'],.5)
            self.assertEqual(options['zoom'],25)
            self.assertTrue(options['traffic_enabled'] and options['ollama'])
            self.assertEqual(options['marks'],w.marks)
            self.assertEqual(options['center_mode'],'Automática')
            w.set_busy(False)
            w.low.setValue(31)
            w.export()
            submit.assert_called_once()

    def test_gpu_preview_and_fallback(self):
        import numpy as np
        from PySide6.QtCore import QSize
        from PySide6.QtMultimedia import QVideoFrame, QVideoFrameFormat
        from preview_gpu import Projector
        fmt=QVideoFrameFormat(QSize(3072,16),QVideoFrameFormat.Format_NV12)
        fmt.setColorSpace(QVideoFrameFormat.ColorSpace_BT709)
        fmt.setColorRange(QVideoFrameFormat.ColorRange_Full)
        frame=QVideoFrame(fmt)
        self.assertTrue(frame.map(QVideoFrame.WriteOnly))
        try:
            np.frombuffer(frame.bits(0),np.uint8)[:]=80
            np.frombuffer(frame.bits(1),np.uint8)[:]=128
        finally:
            frame.unmap()
        player=self.w.player
        player.coords=np.zeros((2,16,8),np.uint32)
        player.projector=False
        player.frame(frame)
        self.assertEqual(player.stage.image.size(),QSize(8,16))
        try:gpu=Projector()
        except (AttributeError,OSError,RuntimeError) as exc:self.skipTest(str(exc))
        try:
            image=gpu.render(frame,player.coords)
            self.assertEqual(image.pixelColor(0,0).getRgb(),(80,80,80,255))
        finally:gpu.close()

    def test_component_install_enables_analysis(self):
        import components
        from PySide6.QtCore import QTimer
        w=self.w
        w.opts['traffic']=False
        def choose():
            dialog=self.app.activeModalWidget()
            next(b for b in dialog.findChildren(ui.QPushButton) if b.text()=='Instalar').click()
        def finish():
            dialog=self.app.activeModalWidget()
            if dialog.installing:
                QTimer.singleShot(20,finish)
            else:dialog.accept()
        QTimer.singleShot(20,choose)
        QTimer.singleShot(100,finish)
        with patch.object(components,'installed',return_value=False),patch.object(components,'install',return_value=True) as install:
            w.component_panel()
            self.assertEqual(install.call_args.args[0],'traffic')
        self.assertTrue(w.opts['traffic'])

    def test_inline_camera(self):
        w=self.w
        w.show_page(1)
        w.controls['center_mode']['Manual'].click()
        w.zoom_slider.setValue(5)
        self.assertEqual(w.opts['center_mode'],'Manual')
        self.assertEqual(w.opts['zoom'],25)
        w.show_page(2)
        self.assertIsNone(self.app.activeModalWidget())

    def test_preview_before_alignment(self):
        w=self.w
        w.info=dict(src='ride.insv',proxy='ride.lrv',dual=True,insv=True,duration=90)
        with patch.object(ui,'submit') as submit,patch.object(w.player,'load') as load:
            w.preview()
            self.assertTrue(w.player.stage.loading)
            self.assertEqual(submit.call_count,2)
            submit.call_args_list[0].args[1]((None,'',{},0))
            self.assertEqual(load.call_args.args[0],'ride.insv')
            w.toggle_quality()
            submit.call_args_list[2].args[1]((None,'',{},0))
            self.assertEqual(load.call_args.args[0],'ride.lrv')

    def test_stale_preview_is_ignored(self):
        w=self.w
        w.info=dict(src='first.insv',proxy='first.lrv',dual=True)
        with patch.object(ui,'submit') as submit,patch.object(w.player,'load') as load:
            w.preview()
            first=submit.call_args.args[1]
            w.info=dict(src='second.insv',proxy='second.lrv',dual=True)
            w.preview()
            first((None,None,{}))
            load.assert_not_called()

    def test_switching_files_resets_only_per_ride_options(self):
        w=self.w
        w.info=dict(src='a.insv')
        w.marks={40:['Acidente']}
        w.opts.update(center_mode='Manual',manual=(4,1),zoom=20)
        with patch.object(ui.shutil,'which',return_value='mock-tool'), patch.object(ui,'submit') as submit,patch.object(w,'preview'):
            w.open_source('b.insv')
            submit.call_args.args[1](dict(src='b.insv',duration=45,insv=True))
        self.assertEqual(w.marks,{})
        self.assertEqual(w.opts['manual'],(0,0))
        self.assertEqual(w.opts['center_mode'],'Automática')
        self.assertEqual(w.opts['zoom'],20)


if __name__=='__main__':
    unittest.main()
