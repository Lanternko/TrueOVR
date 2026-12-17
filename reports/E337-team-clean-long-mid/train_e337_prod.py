"""E-337（gpu5090）：訓練修乾淨 long/mid（threeValue + mid 小樣本收縮）的四異質家族全 5 季正式權重。
每家族 5-fold × 2 seeds = 10 模型，共 40 個正式 .pt 權重（對齊線上 E337_SEEDS=2 速度與 4 季 LOSO 驗證）。"""
import argparse, json, os, sys, time
import numpy as np
import torch

ALL_SEASONS = ['2021-22', '2022-23', '2023-24', '2024-25', '2025-26']


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--e227', required=True); ap.add_argument('--e315', required=True)
    ap.add_argument('--e321', required=True); ap.add_argument('--e337', required=True)
    ap.add_argument('--dob', required=True); ap.add_argument('--clean', required=True)
    ap.add_argument('--out', required=True); ap.add_argument('--seeds', type=int, default=2)
    args = ap.parse_args()

    sys.path.insert(0, args.e227); sys.path.insert(0, args.e315)
    sys.path.insert(0, args.e321); sys.path.insert(0, args.e337)
    import e227_common, e227_model, e315_lib, e321_scaleup_loso as e321, e337_loso_run as e337

    os.makedirs(args.out, exist_ok=True)
    dev = 'cuda' if torch.cuda.is_available() else 'cpu'
    dob = e321.load_dob(args.dob)
    clean_lm = json.load(open(args.clean, encoding='utf-8'))
    feat_cache = {s: e337.build_features_clean(s, e227_model, e227_common, e315_lib, e321, dob, clean_lm) for s in ALL_SEASONS}
    F_dim = len(next(iter(feat_cache['2025-26'].values()))[0])
    rows = e227_common.load_rows(ALL_SEASONS)
    print(f'E-337 PROD dev={dev} seasons=5 rows={len(rows)} F={F_dim} seeds_per_fold={args.seeds}', flush=True)

    fams = ('SetPool_age', 'Ridge_age', 'D_add_age', 'M2_age')
    t0 = time.time()
    for fold in range(5):
        tr = [r for r in rows if r['fold'] != fold]; va = [r for r in rows if r['fold'] == fold]
        means = e227_model.season_means(tr); s2 = e227_model.sigma2_of(tr, means)
        Tt = e321.swap_augment(e321.build_tensors(tr, feat_cache, means, F_dim))
        Tv = e321.build_tensors(va, feat_cache, means, F_dim)
        for s_i in range(args.seeds):
            sd = fold * args.seeds + s_i + 200
            for fam in fams:
                net = e321.train_one(fam, sd, Tt, Tv, s2, dev, e315_lib)
                torch.save(net.state_dict(), os.path.join(args.out, f'{fam}_f{fold}_s{s_i}.pt'))
        print(f'  fold {fold} done ({4 * args.seeds} models) elapsed {round(time.time()-t0)}s', flush=True)
    json.dump({'seasons': ALL_SEASONS, 'F': F_dim, 'fams': list(fams), 'models_per_fam': 5 * args.seeds},
              open(os.path.join(args.out, 'meta.json'), 'w'), indent=2)
    print(f'ALL_DONE_E337_PROD total {round(time.time()-t0)}s', flush=True)


if __name__ == '__main__':
    main()
