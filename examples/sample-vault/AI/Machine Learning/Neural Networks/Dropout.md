# Dropout

## Definition

A regularization technique for neural networks that randomly sets a fraction of neuron activations to zero during training, preventing complex co-adaptations on the training data.

## Key Points

- Forces the network to learn more robust features that are not dependent on specific neurons.
- Can be seen as training an ensemble of many thinned networks simultaneously.
- Applied only during the training phase, not during inference or testing.
- A dropout rate (e.g., 0.5) determines the probability of a neuron being dropped.

## Example

During training, randomly deactivating 50% of the neurons in a hidden layer of a neural network.

## Related

[[Regularization]]
[[Overfitting]]
[[Neural Networks]]



