"""Regenerate dissertation figures from saved consolidated evaluation outputs."""
import argparse
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import pandas as pd
from sklearn.metrics import confusion_matrix, ConfusionMatrixDisplay, roc_curve, auc


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parent.parent)
    args = parser.parse_args()
    data = args.root / 'datasets' / 'consolidated_evaluation'
    out = args.root / 'results' / 'figures'
    out.mkdir(parents=True, exist_ok=True)
    p = pd.read_csv(data / 'predictions.csv')
    t = pd.read_csv(data / 'threshold_sensitivity.csv').sort_values('threshold')
    f = pd.read_csv(data / 'rf_feature_importance.csv').sort_values('importance')
    y = p['label']

    def save(fig, filename):
        fig.tight_layout()
        fig.savefig(out / filename, dpi=300, bbox_inches='tight')
        plt.close(fig)
        print(out / filename)

    fig, ax = plt.subplots(figsize=(6, 4))
    counts = y.value_counts().reindex([0, 1], fill_value=0)
    bars = ax.bar(['Normal', 'Anomalous'], counts)
    ax.bar_label(bars, padding=3)
    ax.set(ylabel='Observations', title=f'Evaluation dataset (n={len(y)})', ylim=(0, max(counts)*1.15))
    save(fig, 'Figure_5_1_class_distribution.png')

    for prefix, name, number in [('if', 'Isolation Forest', 2), ('rf', 'Random Forest', 3)]:
        fig, ax = plt.subplots(figsize=(6, 5))
        cm = confusion_matrix(y, p[f'{prefix}_prediction'], labels=[0, 1])
        ConfusionMatrixDisplay(cm, display_labels=['Normal', 'Anomaly']).plot(ax=ax, colorbar=False)
        ax.set_title(f'{name} confusion matrix (default threshold)')
        save(fig, f'Figure_5_{number}_confusion_matrix.png')

    fig, ax = plt.subplots(figsize=(6, 5))
    for prefix, name in [('if', 'Isolation Forest'), ('rf', 'Random Forest')]:
        fpr, tpr, _ = roc_curve(y, p[f'{prefix}_score'])
        ax.plot(fpr, tpr, label=f'{name} (AUC = {auc(fpr,tpr):.4f})')
    ax.plot([0,1], [0,1], '--', label='Chance')
    ax.set(xlabel='False-positive rate', ylabel='True-positive rate', title='ROC curve comparison', xlim=(0,1), ylim=(0,1.03))
    ax.legend(loc='lower right')
    save(fig, 'Figure_5_4_ROC.png')

    fig, ax = plt.subplots(figsize=(8, 5))
    for col, name in [('precision','Precision'), ('recall','Recall'), ('f1','F1-score'), ('false_positive_rate','False-positive rate')]:
        ax.plot(t['threshold'], t[col], label=name)
    best = t.loc[t['f1'].idxmax(), 'threshold']
    ax.axvline(0, linestyle='--', label='Default threshold')
    ax.axvline(best, linestyle=':', label=f'Exploratory max F1 ({best:.4f})')
    ax.set(xlabel='Anomaly-score threshold (higher score = more anomalous)', ylabel='Metric value', title='Isolation Forest threshold sensitivity (test-set exploration)', ylim=(0,1.05))
    ax.legend(fontsize=8)
    save(fig, 'Figure_5_5_threshold.png')

    fig, ax = plt.subplots(figsize=(8, 6))
    ax.barh(f['feature'], f['importance'])
    ax.set(xlabel='Impurity-based feature importance', title='Random Forest feature importance')
    save(fig, 'Figure_5_6_importance.png')

if __name__ == '__main__':
    main()
