"""E-337（gpu5090）：把球隊 44 欄輸入的 2 個壞掉單項修乾淨後重跑 4 季 4,910 場 LOSO（同 E-321 四家族 160 模型）：
  1. `long`（原本只看 3P% 沒算產量）改為嚴格因果 `threeValue`（產量 × 收縮三分命中率超額）
  2. `mid`（原本小樣本灌水如 Isaiah Joe=98.8）依該季出賽分鐘數向 0（聯盟均值）做貝葉斯收縮 w = min/(min+400)
對照 E-321 基準（C0 0.20897 / C1 0.20850 / C2 0.20302）。"""
import argparse, json, os, sys, time
import numpy as np
import torch

ALL_SEASONS = ['2021-22', '2022-23', '2023-24', '2024-25', '2025-26']


def build_features_clean(season, e227_model, e227_common, e315_lib, e321, dob, clean_lm):
    base = e321.build_features_age(season, e227_model, e227_common, e315_lib, dob)
    cl = clean_lm.get(season, {})
    tv_vals = [v['tv'] for v in cl.values() if v['min'] >= 200.0]
    tv_mu = float(np.mean(tv_vals)); tv_sd = float(np.std(tv_vals) + 1e-6)

    idx_long = e227_common.ATTRS.index('long')  # 0
    idx_mid = e227_common.ATTRS.index('mid')    # 1

    out = {}
    for pid, (v, m) in base.items():
        nv = v.copy(); nm = m.copy()
        rec = cl.get(str(pid))
        if rec is not None and rec['min'] >= 50.0:
            nv[idx_long] = float(np.clip((rec['tv'] - tv_mu) / tv_sd, -4.0, 4.5))
            nm[idx_long] = 1.0
            if nm[idx_mid] > 0.5:
                w_m = rec['min'] / (rec['min'] + 400.0)
                nv[idx_mid] = float(nv[idx_mid] * w_m)
        out[pid] = (nv, nm)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--e227', required=True); ap.add_argument('--e315', required=True)
    ap.add_argument('--e321', required=True); ap.add_argument('--data', required=True)
    ap.add_argument('--dob', required=True); ap.add_argument('--clean', required=True)
    ap.add_argument('--out', required=True); ap.add_argument('--seasons', default='2022-23,2023-24,2024-25,2025-26')
    args = ap.parse_args()

    sys.path.insert(0, args.e227); sys.path.insert(0, args.e315); sys.path.insert(0, args.e321)
    import e227_common, e227_model, e315_lib, e321_scaleup_loso as e321

    os.makedirs(args.out, exist_ok=True)
    dev = 'cuda' if torch.cuda.is_available() else 'cpu'
    dob = e321.load_dob(args.dob)
    clean_lm = json.load(open(args.clean, encoding='utf-8'))
    feat_cache = {s: build_features_clean(s, e227_model, e227_common, e315_lib, e321, dob, clean_lm) for s in ALL_SEASONS}
    F_dim = len(next(iter(feat_cache['2024-25'].values()))[0])
    print(f'E-337 clean long/mid loaded DOB={len(dob)}, F={F_dim}', flush=True)

    fams = ('M2_age', 'D_add_age', 'SetPool_age', 'Ridge_age')
    for vs in args.seasons.split(','):
        out_f = os.path.join(args.out, f'loso_e337-{vs}.json')
        if os.path.exists(out_f):
            print('skip', vs, flush=True); continue
        t0 = time.time()
        tr_seasons = [s for s in ALL_SEASONS if s != vs]
        prior_s = ALL_SEASONS[ALL_SEASONS.index(vs) - 1]
        print(f'=== E-337 LOSO val={vs} (prior={prior_s}) ===', flush=True)
        rows = e227_common.load_rows(tr_seasons)
        fam_nets = {fam: [] for fam in fams}
        for fold in range(5):
            tr = [r for r in rows if r['fold'] != fold]; va = [r for r in rows if r['fold'] == fold]
            means = e227_model.season_means(tr); s2 = e227_model.sigma2_of(tr, means)
            Tt = e321.swap_augment(e321.build_tensors(tr, feat_cache, means, F_dim))
            Tv = e321.build_tensors(va, feat_cache, means, F_dim)
            for s_i in range(2):
                sd = fold * 2 + s_i
                for fam in fams:
                    fam_nets[fam].append(e321.train_one(fam, sd, Tt, Tv, s2, dev, e315_lib))
        print(f'  trained 40 models in {round(time.time()-t0)}s', flush=True)
        preds, avg_poss = e321.predict_season(vs, fam_nets, prior_s, feat_cache, args.e227, args.data, e227_common, dev)
        json.dump({'val_season': vs, 'prior_season': prior_s, 'avg_poss': avg_poss, 'preds': preds}, open(out_f, 'w'))
        print(f'DONE E-337 {vs} total {round(time.time()-t0)}s', flush=True)


if __name__ == '__main__':
    main()
