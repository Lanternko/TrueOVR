"""E-228 共用：載入權重、賽前特徵、位置規則、抽樣、淨值。不讀任何比賽結果。"""
import csv, gzip, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
E227 = os.environ.get('E227_SRC', os.path.join(ROOT, 'reports', 'E227-lineup-transformer-r2'))
E223 = os.path.join(ROOT, 'reports', 'E223-team-rating', 'work')
sys.path.insert(0, E227)
import numpy as np, torch
from e227_common import load_player_table
from e227_model import LineupNet, base_feats, n_feat, predict

KIND = 'stats'; F = n_feat(KIND)
POS = torch.tensor(list(range(5)) * 2).unsqueeze(0); SIDE = torch.tensor([0] * 5 + [1] * 5).unsqueeze(0)


class Ctx:
    def __init__(self, weights, prior, dev='cpu'):
        self.dev = dev; self.nets = []; self.weights_name = weights; self.F = F
        if weights in ('E337-4FAM', 'E333-4FAM'):
            # E-337 / E-333 四異質家族正式權重：SetPool_age + Ridge_age + D_add_age + M2_age（44 欄含年齡曲線）
            import glob as _glob
            e315_dir = os.path.join(ROOT, 'reports', 'E315-multiseason-rapm-ens')
            e321_dir = os.path.join(ROOT, 'reports', 'E321-team-scaleup-4fam')
            for d_ in (e315_dir, e321_dir):
                if d_ not in sys.path:
                    sys.path.insert(0, d_)
            from e315_lib import AdditiveOnlyNet, LineupNetA1
            from e321_scaleup_loso import DeepSetPairwiseNet, LinearLineupNet
            self.F = F + 3
            if weights == 'E337-4FAM':
                wdir = os.path.join(ROOT, 'reports', 'E337-team-clean-long-mid', 'weights_prod')
                max_seeds = int(os.environ.get('E337_SEEDS', '2'))
            else:
                wdir = os.path.join(ROOT, 'reports', 'E333-team-prod-4fam', 'weights_prod')
                max_seeds = int(os.environ.get('E333_SEEDS', '2'))
            builders = [
                ('SetPool_age', lambda: DeepSetPairwiseNet(self.F)),
                ('Ridge_age', lambda: LinearLineupNet(self.F)),
                ('D_add_age', lambda: AdditiveOnlyNet(self.F)),
                ('M2_age', lambda: LineupNetA1(self.F)),
            ]
            for fam, ctor in builders:
                files = [f for f in sorted(_glob.glob(os.path.join(wdir, f'{fam}_f*_s*.pt')))
                         if int(os.path.basename(f).rsplit('_s', 1)[1].split('.')[0]) < max_seeds]
                assert len(files) >= 5, f'{weights} weights missing for {fam} in {wdir}'
                for wf in files:
                    n = ctor(); n.load_state_dict(torch.load(wf, map_location='cpu')); n.eval(); self.nets.append(n.to(dev))
        elif weights == 'E315-ENS-MD':
            # E-315 選項 A：M2_full（10 模型 LineupNet）＋ D_add_full（10 模型 AdditiveOnlyNet）50/50 異質集成
            import glob as _glob
            e315_dir = os.path.join(ROOT, 'reports', 'E315-multiseason-rapm-ens')
            if e315_dir not in sys.path:
                sys.path.insert(0, e315_dir)
            from e315_lib import AdditiveOnlyNet, LineupNetA1
            wdir = os.path.join(e315_dir, 'weights_full')
            m2_files = sorted(_glob.glob(os.path.join(wdir, 'M2_full-f*-s*.pt')))
            da_files = sorted(_glob.glob(os.path.join(wdir, 'D_add_full-f*-s*.pt')))
            assert len(m2_files) == 10 and len(da_files) == 10, f'E315-ENS-MD weights missing in {wdir}'
            for wf in m2_files:
                n = LineupNetA1(F); n.load_state_dict(torch.load(wf, map_location='cpu')); n.eval(); self.nets.append(n.to(dev))
            for wf in da_files:
                n = AdditiveOnlyNet(F); n.load_state_dict(torch.load(wf, map_location='cpu')); n.eval(); self.nets.append(n.to(dev))
        else:
            W = {'T2425': os.path.join(HERE, 'results', 'weights', 'T2425-{}.pt'),
                 'E227-R2-stats': os.path.join(E227, 'results', 'weights', 'R2-stats-{}.pt'),
                 'E306-R3': os.path.join(ROOT, 'reports', 'E306-team-model-r3', 'results', 'weights', 'full-{}.pt')}[weights]
            for sd in range(5):
                n = LineupNet(F); n.load_state_dict(torch.load(W.format(sd), map_location='cpu')); n.eval(); self.nets.append(n.to(dev))
        self.tab = load_player_table(prior); self.B = base_feats(prior, KIND)
        self.med_h = float(np.median([d['heightInches'] for d in self.tab.values() if d.get('heightInches') is not None]))
        poss = 0.0; gids = set()      # 聯盟每隊每場回合數：prior 季 split=train 的 stint（賽前資訊）
        with gzip.open(os.path.join(E227, 'data', f'stints-train-{prior}.csv.gz'), 'rt', encoding='utf-8') as f:
            for r in csv.DictReader(f):
                if r['possa'] != '' and r['possb'] != '':
                    poss += float(r['possa']) + float(r['possb']); gids.add(r['gid'])
        self.avg_poss = poss / 2 / len(gids)

    def vec(self, p):
        v = self.B.get(str(p))      # 賽前表沒有的人：全 0、遮罩 0
        return np.zeros(2 * self.F, np.float32) if v is None else np.concatenate([v[0], v[1]]).astype(np.float32)

    def hkey(self, p):      # E-225 infer_positions：身高升冪，平手 pass+creation 高者在前，再用 pid；缺身高用中位數
        d = self.tab.get(str(p)) or {}
        h = d.get('heightInches'); h = self.med_h if h is None else h
        return (h, -((d.get('pass') or 0.0) + (d.get('creation') or 0.0)), str(p))

    def prep(self, rot):
        pids = [p for p, m in rot]; mins = np.array([m for p, m in rot], float)
        order = sorted(range(len(pids)), key=lambda j: self.hkey(pids[j])); rank = np.empty(len(pids), int); rank[order] = np.arange(len(pids))
        return np.stack([self.vec(p) for p in pids]), np.log(mins), rank

    @staticmethod
    def draw(R, lm, rank, rng, N):
        g = lm[None, :] + rng.gumbel(size=(N, len(lm)))          # Gumbel top-k＝依分鐘比例無放回
        top = np.argsort(-g, axis=1)[:, :5]
        top = np.take_along_axis(top, np.argsort(rank[top], axis=1), axis=1)   # 依身高規則排成位置 0..4
        return R[top]

    def net100(self, H5, A5):
        """H5、A5：[N,5,2F]（位置已排）。回傳 [5 seed, N]：H 隊視角每 100 回合淨值（H 當 A 與 H 當 B 各算一次取平均）。"""
        N = len(H5)
        X = torch.from_numpy(np.concatenate([np.concatenate([H5, A5], 1), np.concatenate([A5, H5], 1)], 0))
        T = [X, POS.expand(2 * N, -1), SIDE.expand(2 * N, -1)]; out = np.zeros((len(self.nets), N))
        for s, m in enumerate(self.nets):
            o = predict(m, T, self.dev, bs=8192)[:, :, 0].numpy(); d = 100.0 * (o[:, 0] - o[:, 1])
            out[s] = 0.5 * (d[:N] - d[N:])
        return out
