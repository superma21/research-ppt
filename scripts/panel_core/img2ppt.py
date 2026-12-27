"""img2ppt-lite cutout helpers adapted for RGB buffers.
Copyright (c) 2026 TianLin0509, MIT. See ../../THIRD_PARTY_NOTICES.md.
"""
import numpy as np
import cv2

def mode_color(pixels):
    """众数色. pixels: (N,3) uint8. 量化到 4 级/通道再回中心值, 抗噪."""
    if len(pixels) == 0:
        return np.array([255, 255, 255], dtype=np.uint8)
    if len(pixels) > 20000:
        idx = np.random.default_rng(0).choice(len(pixels), 20000, replace=False)
        pixels = pixels[idx]
    q = (pixels // 4).astype(np.int32)
    keys = q[:, 0] * 4096 + q[:, 1] * 64 + q[:, 2]
    vals, counts = np.unique(keys, return_counts=True)
    k = vals[np.argmax(counts)]
    # 用该量化桶内像素的均值作为代表色(比桶中心更准)
    sel = pixels[keys == k]
    return sel.mean(axis=0).astype(np.uint8)


def remove_regions(img, mask, ring_kernel=25, inpaint_radius=3):
    """把 mask 区域抹掉: 每个连通块用外围环形众数色填充, 再 TELEA 平滑边缘."""
    if mask.max() == 0:
        return img.copy()
    out = img.copy()
    n, labels = cv2.connectedComponents(mask)
    all_mask = mask > 0
    for i in range(1, n):
        m = (labels == i).astype(np.uint8)
        ring = cv2.dilate(m, np.ones((ring_kernel, ring_kernel), np.uint8)) > 0
        ring &= ~all_mask
        px = out[ring] if ring.any() else out[~all_mask]
        out[m > 0] = mode_color(px)
    out = cv2.inpaint(out, mask, inpaint_radius, cv2.INPAINT_TELEA)
    return out
