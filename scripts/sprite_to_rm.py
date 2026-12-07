# I_Sprite_Walk で描いた歩き絵（3 列 x 4 行）を、ツクール MV/MZ の歩き絵（1 コマ 48px、144x192、背景は透明）に縮める。
# 描いた絵がドット絵の画風（1 ドットが塊になっている）であることが前提。色を減らして、区画ごとに一番多い色を取る。
# なめらかなアニメ絵を縮めると、目が潰れて輪郭が崩れる。輪郭や目を後から描き足す処理は継ぎはぎになったのでやめた。
# 足もとはコマの下にそろえる。人の背は既定で 44px（ツクールの素材の人と同じくらい）。
# 縮めたあとに直すこと:
#   縁の白いドット: 縁の 2〜3 画素は背景の白が混ざった色なので、区画の色は内側の画素から取る
#   輪郭の欠け: 三方以上を人のドットに囲まれた透明のドットは、まわりの色で埋める
#   目のちらつき: 3 コマは別々に描かれていて顔が少しずつ違う。踏み出しのコマの頭（帽子から顎まで）を、
#                 真ん中の立ちのコマの頭に差し替える。体は各コマのまま残す（体の揺れは歩いて見えるので消さない）
# 使い方（コンテナの中）: python3 scripts/sprite_to_rm.py <入力> <出力> [色数=24] [人の背の目安 px=44]
import sys
import numpy as np
from PIL import Image
from scipy import ndimage as nd

src = np.asarray(Image.open(sys.argv[1]).convert('RGB')).astype(np.float32) / 255
ncol = int(sys.argv[3]) if len(sys.argv) > 3 else 24
TH = int(sys.argv[4]) if len(sys.argv) > 4 else 44
HEAD = 0.62                                # 人の背のうち、上からこの割合までを頭として立ちのコマにそろえる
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
LIGHT = (PAL.min(1) > 150) & (PAL.astype(int).max(1) - PAL.min(1) < 60)   # 白っぽい色（背景が混ざりやすい）

O = np.full((192, 144), -1, np.int64)      # 縮めた絵（パレットの番号、-1 は透明）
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
        # 縁から 1/3 ドット分の内側（背景の白が混ざっていない画素）
        core = nd.binary_erosion(fg, iterations=max(1, int(k / 3)))
        for y in range(48):
            for x in range(48):
                ys, ye = int(y * k), int((y + 1) * k); xs, xe = int(x * k), int((x + 1) * k)
                m = fg[ys:ye, xs:xe]
                if not (m.size and m.mean() >= 0.4):
                    continue
                blk = ci[ys:ye, xs:xe]
                ids = blk[core[ys:ye, xs:xe]]
                if not ids.size:
                    # 縁だけの区画: 白っぽい色はなるべく取らない
                    ids = blk[m]
                    dark = ids[(ids >= 0) & ~LIGHT[np.maximum(ids, 0)]]
                    if dark.size:
                        ids = dark
                ids = ids[ids >= 0]
                if ids.size:
                    O[r * 48 + y, c * 48 + x] = np.bincount(ids).argmax()


def bbox(a):
    ys, xs = np.where(a >= 0)
    return ys.min(), ys.max(), xs.min(), xs.max()


# 後ろ向き（4 行目）は、描いた絵の下端で踏み出しのコマの足が切れていて、立ちのコマにしか足がない。
# 顔も見えないので、ツクールの素材と同じく 3 コマとも立ちのコマにして、踏み出しのコマは片足を 1 ドット上げる
mid = O[144:192, 48:96].copy()
ys = np.where((mid >= 0).any(1))[0]
wid = np.array([np.ptp(np.where(mid[y] >= 0)[0]) + 1 if (mid[y] >= 0).any() else 0 for y in range(48)])
leg0 = ys[-1]
while leg0 > ys[-1] - 4 and wid[leg0 - 1] < wid[ys[-1] - 6] * 0.8:   # 足（スカートより細い下の数行）
    leg0 -= 1
lx = np.where((mid[leg0:] >= 0).any(0))[0]; lcx = (lx[0] + lx[-1] + 1) // 2
for c, side in ((0, slice(0, lcx)), (2, slice(lcx, 48))):
    cel = mid.copy()
    leg = cel[leg0:, side].copy()
    cel[leg0:, side] = -1
    cel[leg0:47, side] = np.where(leg[1:] >= 0, leg[1:], -1)            # 1 ドット上げる（下の 1 行が消える）
    O[144:192, c * 48:(c + 1) * 48] = cel

# 踏み出しのコマの頭を、立ちのコマの頭に差し替える（正面・横向き）
for r in range(3):
    mid = O[r * 48:(r + 1) * 48, 48:96].copy()
    t, b, _, _ = bbox(mid)
    hc = t + int((b - t) * HEAD)                   # 頭の下端（この行の手前まで）
    mx = np.where((mid[:hc] >= 0).any(0))[0]; mcx = (mx[0] + mx[-1]) / 2
    for c in (0, 2):
        cel = O[r * 48:(r + 1) * 48, c * 48:(c + 1) * 48]
        t2 = bbox(cel)[0]
        dy = t2 - t                                # 頭の上下の揺れはそのコマのまま
        sx = np.where((cel[:hc + dy] >= 0).any(0))[0]
        dx = int(round((sx[0] + sx[-1]) / 2 - mcx))
        new = cel.copy()
        new[:max(0, hc + dy)] = -1
        for y in range(t, hc):
            yy = y + dy
            if not 0 <= yy < 48:
                continue
            for x in range(48):
                xx = x + dx
                if 0 <= xx < 48 and mid[y, x] >= 0:
                    new[yy, xx] = mid[y, x]
        O[r * 48:(r + 1) * 48, c * 48:(c + 1) * 48] = new

# 輪郭の欠けを埋め、離れた 1 ドットを消し、縁の白っぽいドットを直す（コマごとに）
K8 = np.ones((3, 3), int)
K4 = np.array([[0, 1, 0], [1, 0, 1], [0, 1, 0]])
for r in range(4):
    for c in range(3):
        cel = O[r * 48:(r + 1) * 48, c * 48:(c + 1) * 48]
        for _ in range(2):
            op = cel >= 0
            nb = nd.convolve(op.astype(int), K8, mode='constant') - op
            nb4 = nd.convolve(op.astype(int), K4, mode='constant')
            for y, x in zip(*np.where(~op & ((nb >= 5) | (nb4 >= 3)))):
                v = cel[max(0, y - 1):y + 2, max(0, x - 1):x + 2]
                v = v[v >= 0]
                d = v[~LIGHT[v]]
                cel[y, x] = np.bincount(d if d.size else v).argmax()
        op = cel >= 0
        nb = nd.convolve(op.astype(int), K8, mode='constant') - op
        cel[op & (nb <= 1)] = -1
        # まわり 8 マスに同じ色がない 1 ドットのうち、まわりと色が近いもの（似た色の段の混ざり）を、
        # まわりで一番多い色にそろえる。目のハイライトや金具のように色がはっきり違うものは残す
        for _ in range(2):
            new = cel.copy()
            for y, x in zip(*np.where(cel >= 0)):
                v = cel[max(0, y - 1):y + 2, max(0, x - 1):x + 2].ravel()
                v = v[v >= 0]
                if (v == cel[y, x]).sum() > 1:
                    continue
                cnt = np.bincount(v[v != cel[y, x]], minlength=ncol)
                m = int(cnt.argmax())
                if cnt[m] >= 3 and np.linalg.norm(PAL[m].astype(int) - PAL[cel[y, x]]) < 70:
                    new[y, x] = m
            cel[:] = new
        # 縁の白っぽいドットは、内側のとなりの色にする（ブラウスや袖口のように 2 つ以上となり合う白は残す）
        for _ in range(2):
            op = cel >= 0
            lt = op & LIGHT[np.maximum(cel, 0)]
            edge = op & nd.binary_dilation(~op)
            ln = nd.convolve(lt.astype(int), K8, mode='constant') - lt
            for y, x in zip(*np.where(edge & lt & (ln <= 1))):
                v = cel[max(0, y - 1):y + 2, max(0, x - 1):x + 2]
                v = v[(v >= 0) & ~LIGHT[np.maximum(v, 0)]]
                cel[y, x] = np.bincount(v).argmax() if v.size else -1

out = np.zeros((192, 144, 4), np.uint8)
out[O >= 0, :3] = PAL[O[O >= 0]]
out[O >= 0, 3] = 255
Image.fromarray(out).save(sys.argv[2])
