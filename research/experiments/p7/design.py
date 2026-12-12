"""Frozen P7 variant registry; importing it allocates no model runtime."""

SEEDS = (17, 29, 43)
TEMPORAL = (
    "robust",
    "pca",
    "mask",
    "mlp",
    "cnn",
    "rnn",
    "lstm",
    "gru",
    "order_gru",
    "attention",
)
TOPOLOGY = ("true", "none", "identity", "shuffled", "deviation", "prior", "name")
