"""Permutation SHAP for the consolidated IF anomaly score, not tree path length."""
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import shap
from sklearn.ensemble import IsolationForest

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'datasets/consolidated_evaluation'
OUT = ROOT / 'results/shap'
FEATURES = ['prefix_count','path_count','avg_as_path_length','max_as_path_length','unique_next_hops','moas_prefix_count','paths_added','paths_removed','origin_set_changes','best_path_changes','prefix_appearances','prefix_disappearances','max_paths_per_prefix','prefixes_with_multiple_paths','max_alternative_paths','new_path_to_multipath_prefix']

def main():
    OUT.mkdir(parents=True, exist_ok=True)
    df = pd.read_csv(DATA / 'combined_features.csv')
    train = df.loc[(df.source == 'original') & (df.label == 0), FEATURES].fillna(0)
    test = df.loc[df.source == 'automated'].reset_index(drop=True)
    X = test[FEATURES].fillna(0)
    saved = pd.read_csv(DATA / 'predictions.csv')
    keys = ['experiment','run_id','phase','filename','label']
    assert test[keys].equals(saved[keys]), 'Evaluation row mismatch'
    model = IsolationForest(n_estimators=200, contamination=.1, random_state=42, n_jobs=1).fit(train)
    def score(a):
        return -model.decision_function(pd.DataFrame(a, columns=FEATURES))
    scores = score(X)
    np.testing.assert_allclose(scores, saved.if_score, atol=1e-8, rtol=0)
    np.testing.assert_array_equal((model.predict(X)==-1).astype(int), saved.if_prediction)
    # Use all normal training rows as empirical background, preserving frequencies.
    masker = shap.maskers.Independent(train, max_samples=len(train))
    explainer = shap.Explainer(score, masker, algorithm='permutation', seed=42)
    unique = X.drop_duplicates().reset_index(drop=True)
    e = explainer(unique, max_evals= 33*20, silent=True)
    lookup = {tuple(row):i for i,row in enumerate(unique.to_numpy())}
    ix = [lookup[tuple(row)] for row in X.to_numpy()]
    values = e.values[ix]; base = e.base_values[ix]
    np.testing.assert_allclose(base + values.sum(axis=1), scores, atol=1e-8, rtol=0)
    full = shap.Explanation(values=values, base_values=base, data=X.to_numpy(), feature_names=FEATURES)
    pd.concat([test[keys], pd.DataFrame({'if_score':scores,'base_value':base}), pd.DataFrame(values,columns=FEATURES).add_prefix('shap_')],axis=1).to_csv(OUT/'shap_values.csv',index=False)
    imp = pd.DataFrame({'feature':FEATURES,'mean_abs_shap':np.abs(values).mean(axis=0)}).sort_values('mean_abs_shap',ascending=False)
    imp.to_csv(OUT/'shap_importance.csv',index=False)
    shap.plots.bar(full,max_display=16,show=False); plt.tight_layout(); plt.savefig(OUT/'Figure_5_7_SHAP_importance.png',dpi=300,bbox_inches='tight'); plt.close()
    shap.plots.beeswarm(full,max_display=16,show=False); plt.tight_layout(); plt.savefig(OUT/'Figure_5_8_SHAP_beeswarm.png',dpi=300,bbox_inches='tight'); plt.close()
    i = int(np.flatnonzero(test.label.to_numpy()==1)[0]); shap.plots.waterfall(full[i],max_display=16,show=False); plt.tight_layout(); plt.savefig(OUT/'Figure_5_9_SHAP_attack_example.png',dpi=300,bbox_inches='tight'); plt.close()
    report = f'Normal training rows: {len(train)}\nEvaluation rows: {len(X)}\nUnique evaluation vectors: {len(unique)}\nScore max error vs saved: {np.max(np.abs(scores-saved.if_score)):.3g}\nSHAP additivity max error: {np.max(np.abs(base+values.sum(axis=1)-scores)):.3g}\nExample: {test.loc[i,keys].to_dict()}\nExample anomaly score: {scores[i]}\nBackground score: {base[i]}\nSHAP version: {shap.__version__}\n' + imp.to_string(index=False)
    (OUT/'verification.txt').write_text(report,encoding='utf-8'); print(report)

if __name__ == '__main__': main()
