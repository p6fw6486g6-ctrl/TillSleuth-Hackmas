import unittest,struct,artwork
from guest_service import snapshot
from build_guest import payloads
class V2(unittest.TestCase):
    def test_canvas(self):
        for n in artwork.LAYERS:
            raw=artwork.read(n)
            self.assertEqual(struct.unpack('>IIBB',raw[16:26]),(1200,952,8,6))
    def test_no_guest_cherry(self):
        self.assertNotIn(artwork.CHERRY,snapshot())
        self.assertNotIn(artwork.LAYERS[-1],payloads())
        for path,name in artwork.GUEST.items():
            self.assertEqual(snapshot()[path],('image/png',artwork.read(name)))
