import unittest

import numpy as np

from wirxn.quality import TONES
from wirxn.structure import (compare, covariance_spectrum, disjoint_positions, equal_n,
                             equal_time_bins, features, rms, split_baseline)


class StructureTests(unittest.TestCase):
    def test_gain_ramp_and_dc_isolation(self):
        base = np.exp(0.005*TONES + 1j*0.002*TONES**2)
        h = np.stack([base,base*3*np.exp(1j*(0.7+0.04*TONES)),base.copy()])
        h[2,TONES==0] *= 12j
        a,q = features(h)
        self.assertEqual((a.shape,q.shape),((3,56),(3,52)))
        for i in (1,2):
            np.testing.assert_allclose(a[0],a[i],atol=1e-12)
            np.testing.assert_allclose(q[0],q[i],atol=1e-12)
        np.testing.assert_allclose(q,np.exp(1j*0.004),atol=1e-12)
        h[2,TONES==3] *= 2*np.exp(0.25j)
        a2,q2 = features(h)
        self.assertGreater(rms(a2[2]-a[0]),0.1)
        self.assertEqual(np.count_nonzero(abs(q2[2]-q[0])>1e-9),3)

    def test_invalid_vectors_and_undefined_reference(self):
        for h in (np.ones((1,57)), np.zeros((1,57),complex), np.full((1,57),np.nan+0j),
                  np.ones((1,56),complex)):
            with self.assertRaises(ValueError):
                features(h)
        h = np.ones((2,57),complex)
        # Opposing curvature at one center yields an undefined reference direction.
        h[1,10] = 1j
        fit = compare([0,200_000_000],[400,400],h,(0,300_000_000))
        self.assertTrue(np.isnan(fit["static"][:,1]).all())
        self.assertTrue(np.isfinite(fit["static"][:,0]).all())
        empty = compare([0,1],[400,800],h,(2,3))
        self.assertEqual(empty["reference_count"],0)
        self.assertTrue(np.isnan(empty["static"]).all())

    def test_covariance_hand_calculation(self):
        # Rows minus their mean = (+/-1,0). Eigenvalues of sample covariance = (2,0).
        np.testing.assert_allclose(covariance_spectrum([[1,0],[-1,0]]),[1,1,1])
        np.testing.assert_allclose(covariance_spectrum([[1,0],[-1,0],[0,1],[0,-1]]),
                                   [np.sqrt(2/3),2,0.5])
        self.assertAlmostEqual(float(rms(np.array([3,4j]))),np.sqrt(12.5))
        flat = covariance_spectrum([[1,1],[1,1]])
        self.assertEqual(flat[0],0)
        self.assertTrue(np.isnan(flat[1:]).all())
        self.assertTrue(np.isnan(covariance_spectrum([[1,2]])).all())

    def test_disjoint_subsamples_and_same_bin_endpoints(self):
        t = np.arange(10)*100_000_000
        k = np.arange(10)[:,None]
        h = np.exp(0.00002*k**2*TONES + 1j*0.00005*k**2*TONES**2)
        gi = [400]*10
        fit = compare(t,gi,h,(0,300_000_000))
        np.testing.assert_array_equal(disjoint_positions([0,1,2,4,5]),[0,2,3])
        with self.assertRaises(ValueError):
            disjoint_positions([2,2])
        bounds = (0,1_000_000_000)
        n,a = equal_n(fit,t,bounds,3,8,17)
        self.assertEqual(n,5)
        self.assertTrue(np.isfinite(a).all())
        np.testing.assert_array_equal(a,equal_n(fit,t,bounds,3,8,17)[1])
        self.assertTrue(np.isnan(equal_n(fit,t,bounds,6,2,17)[1]).all())
        bins = equal_time_bins(fit,t,gi,(0,1_200_000_000),300_000_000,3,2)
        self.assertEqual([(f,p) for _,f,p,_ in bins],[(3,2),(3,2),(3,2),(1,0)])
        self.assertTrue(np.isnan(bins[-1][3]).all())
        halves = split_baseline(t,gi,h,(0,300_000_000),(300_000_000,600_000_000),min_frames=3)
        self.assertEqual([(a,b) for a,b,_ in halves],[(3,3),(3,3)])
        self.assertGreater(halves[0][2][0],0)
        sparse = split_baseline(t,gi,h,(0,300_000_000),(300_000_000,600_000_000))
        self.assertTrue(np.isnan(sparse[0][2]).all())
        with self.assertRaises(ValueError):
            split_baseline(t,gi,h,(0,300_000_000),(200_000_000,600_000_000))
