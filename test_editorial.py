"""Run with python -m unittest test_editorial. No media or external services."""
import unittest
import framing
import peaks
import traffic


class EditingTests(unittest.TestCase):
    def test_traffic_context(self):
        approach='Aproximação possível'
        lateral='Movimento lateral possível'
        events={4:{approach:10},5:{approach:10},12:{lateral:11}}
        self.assertEqual(traffic.editorial(events,{i:20 for i in range(16)},[]),{})
        self.assertEqual(set(traffic.editorial(events,{},[])),{4,5})
        self.assertEqual(traffic.editorial(events,{},[.3]*10),{})
        self.assertIn(12,traffic.editorial(events,{10:50,11:40,12:30},[]))
        self.assertEqual(len(events),3)

    def test_spacing_and_tight_fallback(self):
        def choose(duration,n,old=()):
            return peaks.select([1]*duration,duration,n,12,old,'Inéditos',{},'',None,None,None,
                                traffic={i:{'Outra mota':6} for i in (20,52,170)})[0]
        self.assertEqual(sorted(x[0][0] for x in choose(100,2)),[4,79])
        self.assertEqual(sorted(x[0][0] for x in choose(36,3)),[0,12,24])
        self.assertRaises(ValueError,choose,36,3,[(0,1,'estrada')])

    def test_window_guards(self):
        self.assertEqual(framing.early_start(0,12,[],[],20),3)
        self.assertEqual(framing.early_start(0,12,[],[],14),0)
        block=[(13,5,'estrada')]
        self.assertEqual(framing.early_start(0,12,block,[],20),0)
        self.assertEqual(framing.early_start(0,12,[],block,20),0)

    def test_openings(self):
        for length in range(5,61):
            for pref in ('Só estrada','Estrada','Condutor','Equilibrado'):
                for speed in (True,False):
                    for road in (True,False):
                        cuts=framing.montage(length,pref,speed,road_first=road)
                        end=0
                        for a,b,rider in cuts:
                            self.assertEqual(a,end)
                            self.assertLess(a,b)
                            self.assertFalse(rider and (a<=length/2<b or pref=='Só estrada'))
                            end=b
                        self.assertEqual(end,length)
                        if road:self.assertFalse(cuts[0][2])
        self.assertTrue(framing.montage(12,'Equilibrado')[0][2])
        self.assertEqual(framing.montage(12,'Equilibrado',incident=True),[(0,12,False)])

    def test_front_zoom(self):
        import engine
        self.assertEqual(framing.ZOOM_LEVELS, (0,5,10,15,20,25,30))
        previous=(180,180)
        for z in framing.ZOOM_LEVELS:
            angles=framing.fov(z)
            self.assertTrue(all(0<a<b for a,b in zip(angles,previous)))
            previous=angles
            self.assertEqual(engine.view(20,True,zoom=z),engine.view(20,True))
            self.assertIn(f'h_fov={angles[0]}',engine.view(20,zoom=z))

    def test_dashboard_consensus(self):
        import centering as c
        blank=bytes(c.W*c.H*3)
        frame=bytearray(blank)
        for x in (80,160):
            for y in range(365,384):
                i=3*(y*c.W+x)
                frame[i:i+90]=bytes((190,30,30))*30
        self.assertEqual(c.measure(frame*3+blank*2),(0,0,3))
        self.assertIsNone(c.measure(frame*2+blank*3))
        self.assertIsNone(c.solve((12,3),(12,3),(12,3)))

    def test_alignment(self):
        import centering,engine
        def resolve(mode,angles):
            return centering.resolve('missing.insv',0,12,20,25,mode,angles,True,None,None)
        self.assertTrue(resolve('Automática',(0,0))['fallback'])
        self.assertEqual(resolve('Manual',(-10,2))['yaw'],-10)
        with self.assertRaises(ValueError):resolve('Manual',(11,0))
        self.assertEqual(engine.view(20,True,yaw=6,roll=-1),engine.view(20,True))
        road=dict(view='estrada',pitch=20,yaw=6,roll=-1)
        rider=dict(view='condutor',pitch=0)
        for a,b in [(road,rider),(rider,road)]:
            graph=framing.spin(0,False,a,b,1)
            self.assertIn('yaw 93.00000,v360 roll -0.50000',graph)

    def test_traffic_episode(self):
        approach='Aproximação possível'
        lateral='Movimento lateral possível'
        events={i:{'Outra mota':6} for i in range(56,180)}
        events[60][lateral]=11
        events[102][approach]=10
        events[176][approach]=10
        events[400]={approach:10}
        events[440]={'Possível acidente':14}
        events[640]={lateral:11}
        for mode in ('Melhores','Variados','Inéditos'):
            groups,rows=peaks.select([1]*400,400,4,12,[],mode,{470:120},'',None,None,None,
                                      traffic=events,marks={500:['Presença policial']})
            chosen={row['source_s'] for row in rows if row['selected']}
            self.assertTrue({220,235,250}<=chosen)
            self.assertEqual(len(chosen),4)
            self.assertFalse(any(28<=t<=90 for t in chosen))
            self.assertTrue(any(row['frequent_traffic'] for row in rows))
            self.assertEqual(groups[0][0][0],229)

    def test_adjacent_traffic_labels(self):
        events={40:{'Movimento lateral possível':11},100:{'Aproximação possível':10},
                310:{'Outra mota':6}}
        _,rows=peaks.select([1]*180,180,2,12,[],'Melhores',{},'',None,None,None,traffic=events)
        self.assertEqual({row['source_s'] for row in rows if row['selected']},{20,155})
        self.assertTrue(next(row for row in rows if row['source_s']==50)['nearby_traffic'])

class DecodeTests(unittest.TestCase):
    def test_nvdec_fallback_preserves_arguments(self):
        import centering
        from unittest.mock import Mock,call
        ff=Mock(side_effect=[ValueError('No CUDA'),b'frame'])
        args=('-i','source.insv','-map','0:v:1')
        self.assertEqual(centering.decode(ff,*args),b'frame')
        self.assertEqual(ff.call_args_list,[call('-hwaccel','cuda',*args),call(*args)])

    def test_reference_frames_keep_order_and_invalidate(self):
        import centering
        from unittest.mock import Mock
        ff=Mock(side_effect=lambda *args:args[args.index('-ss')+1])
        self.addCleanup(centering.reference_frames.cache_clear)
        for mtime in (1,1,2):
            frames=centering.reference_frames('source.insv',mtime,0,100,ff)
            self.assertEqual(frames,('10.0','30.0','50.0','70.0','90.0'))
        self.assertEqual(ff.call_count,10)
