"""Regenerate public toy model and held-out examples; optional training dependencies."""
import json
from pathlib import Path
from sklearn.datasets import load_digits
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import train_test_split
import numpy as np
ROOT=Path(__file__).resolve().parent
d=load_digits();x=d.data/16.;xtr,xte,ytr,yte=train_test_split(x,d.target,test_size=.25,random_state=42,stratify=d.target)
m=LogisticRegression(max_iter=500,random_state=42).fit(xtr,ytr)
model={"format":1,"dataset":"scikit-learn load_digits","weights":m.coef_.tolist(),"bias":m.intercept_.tolist(),"classes":m.classes_.tolist()}
samples=[{"id":i,"pixels":row.tolist(),"expected":int(yte[i])} for i,row in enumerate(xte)]
for p,o in [(ROOT/"assets/model.json",model),(ROOT/"assets/heldout.json",samples),(ROOT/"assets/model_card.json",{"train_rows":len(xtr),"test_rows":len(xte),"test_accuracy":float(np.mean(m.predict(xte)==yte)),"seed":42,"dataset":"https://scikit-learn.org/stable/modules/generated/sklearn.datasets.load_digits.html","license_note":"Toy dataset provided by scikit-learn; derived model and examples for reproducibility. No user data."})]:
    p.write_text(json.dumps(o,separators=(",",":"))+"\n")
print(len(xtr),len(xte),float(np.mean(m.predict(xte)==yte)))
