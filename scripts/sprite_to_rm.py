# I_Sprite_Walk で描いた歩き絵（3 列 x 4 行）を、ツクール MV/MZ の歩き絵（1 コマ 48px、144x192、背景は透明）に縮める。
# 描いた絵がドット絵の画風（1 ドットが塊になっている）であることが前提。色を減らして、区画ごとに一番多い色を取るだけにしている。
# なめらかなアニメ絵を縮めると、目が潰れて輪郭が崩れる。輪郭や目を後から直す処理は継ぎはぎになったのでやめた。
# 足もとはコマの下にそろえる。人の背は既定で 44px（ツクールの素材の人と同じくらい）。
# 使い方（コンテナの中）: python3 scripts/sprite_to_rm.py <入力> <出力> [色数=24] [人の背の目安 px=44]
import sys
import numpy as np
from PIL import Image
from scipy import ndimage as nd

src = np.asarray(Image.open(sys.argv[1]).convert('RGB')).astype(np.float32) / 255
ncol = int(sys.argv[3]) if len(sys.argv) > 3 else 24
TH = int(sys.argv[4]) if len(sys.argv) > 4 else 44
H, W = src.shape[:2]
CW, CH = W / 3, H / 4
k = CH / TH                                # 1 ドットに当たる元の画素の幅（マスの高さを人の背に当てる）

# 人の画素だけから ncol 色を k-means で選び、絵全体をその色に置き換える（ぼかしの中間色を消す）
FG = (src.min(2) < 0.88) | ((src.max(2) - src.min(2)) > 0.2)
rng = np.random.default_rng(0)
smp = src[FG][rng.choice(int(FG.sum()), min(60000, int(FG.sum())), replace=False)]
cen = smp[rng.choice(len(smp), ncol, replace=False)]
for _ in range(25):
    lab_ = ((smp[:, None] - cen[None]) ** 2).sum(2).argmin(1)
    cen = np.array([smp[lab_ == i].mean(0) if (lab_ == i).any() else cen[i] for i in range(ncol)])
PAL = (cen * 255).round().astype(np.uint8)
flat = src.reshape(-1, 3)
IDX = np.concatenate([((flat[i:i + 200000, None] - cen[None]) ** 2).sum(2).argmin(1)
                      for i in range(0, len(flat), 200000)]).reshape(H, W)

out = np.zeros((192, 144, 4), np.uint8)
for r in range(4):
    for c in range(3):
        x0 = c * CW + (CW - 48 * k) / 2; y0 = r * CH + CH - 48 * k   # 足もとをマスの下にそろえる
        # 48k 四方の白い窓に、そのマスの中だけを写す（となりのマスがはみ出して入らないように）
        S = int(48 * k)
        cel = np.ones((S, S, 3), np.float32); ci = np.full((S, S), -1, np.int64)
        cx0, cy0 = int(c * CW), int(r * CH)
        sub = src[cy0:int(cy0 + CH), cx0:int(cx0 + CW)]
        isub = IDX[cy0:int(cy0 + CH), cx0:int(cx0 + CW)]
        ox, oy = int(cx0 - x0), int(cy0 - y0)
        xa, ya = max(0, ox), max(0, oy)
        xb, yb = min(S, ox + sub.shape[1]), min(S, oy + sub.shape[0])
        cel[ya:yb, xa:xb] = sub[ya - oy:yb - oy, xa - ox:xb - ox]
        ci[ya:yb, xa:xb] = isub[ya - oy:yb - oy, xa - ox:xb - ox]
        fg = (cel.min(2) < 0.88) | ((cel.max(2) - cel.min(2)) > 0.2)
        fg = nd.binary_opening(fg, iterations=1)
        # 上の行の人の足先が、このマスの上端にはみ出して入ることがある。上端から 15% の中で、
        # 人の幅が一番細い行（何もない行があればそこ）を境目にして、それより上で上端に接しているものを捨てる
        if ya < S:
            span = int(CH * 0.15)
            cnt = fg[ya:ya + span].sum(1)
            if cnt[:3].any():
                cut = ya + int(np.argmin(cnt))
                fg[:cut + 1] = False
        lab, n = nd.label(fg)
        if n:
            sizes = nd.sum(fg, lab, range(1, n + 1))
            keep = [i + 1 for i in range(n) if sizes[i] > sizes.max() * 0.05]
            # 一番大きい塊（本人）以外で、マスの上端に接しているものは、上の行の人の足先がはみ出したもの
            big = int(np.argmax(sizes)) + 1
            keep = [i for i in keep if i == big or not (lab[ya:ya + 3] == i).any()]
            fg = nd.binary_fill_holes(np.isin(lab, keep))
        for y in range(48):
            for x in range(48):
                ys, ye = int(y * k), int((y + 1) * k); xs, xe = int(x * k), int((x + 1) * k)
                m = fg[ys:ye, xs:xe]
                if m.size and m.mean() >= 0.5:
                    ids = ci[ys:ye, xs:xe][m]
                    ids = ids[ids >= 0]
                    if ids.size:
                        out[r * 48 + y, c * 48 + x, :3] = PAL[np.bincount(ids).argmax()]
                        out[r * 48 + y, c * 48 + x, 3] = 255

# 縁に残った白っぽいドット（背景の白が混ざった色）を消す。
# 背景と接していて、まわり 8 マスに同じような明るい色が 1 つ以下のものだけ（ブラウスのような白いまとまりは残す）
light = (out[..., :3].min(2) > 150) & (out[..., :3].astype(int).max(2) - out[..., :3].min(2) < 50)
for _ in range(3):
    op = out[..., 3] > 0
    edge = op & nd.binary_dilation(~op)
    lo = (light & op).astype(int)
    nb = nd.convolve(lo, np.ones((3, 3), int), mode='constant') - lo
    kill = edge & light & (nb <= 1)
    if not kill.any():
        break
    out[kill] = 0
Image.fromarray(out).save(sys.argv[2])
