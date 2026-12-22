# Data and model attribution

Alpaydin, E. & Kaynak, C. (1998). Optical Recognition of Handwritten Digits [Dataset]. UCI Machine Learning Repository. https://doi.org/10.24432/C50P49. [Source dataset](https://archive.ics.uci.edu/dataset/80/optical+recognition+of+handwritten+digits), under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

The 1,797 rows bundled in [scikit-learn load_digits](https://scikit-learn.org/stable/modules/generated/sklearn.datasets.load_digits.html) are a copy of the UCI test set. This project normalizes its pixel counts by 16, splits that subset into 1,347 training and 450 test examples (stratified split, seed 42), and trains a small logistic regression model. The file heldout.json contains the resulting 450 held-out examples, not the original UCI train/test split. The derived sample file is CC BY 4.0; model parameters were fitted for this demonstrator. No user or employer data is included.
