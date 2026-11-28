# Backpropagation

## Definition

An algorithm used to efficiently compute the gradients of the loss function with respect to the weights of a neural network, enabling gradient-based optimization.

## Key Points

- It applies the chain rule of calculus to propagate error gradients backward through the network layers.
- Essential for training deep neural networks by providing the necessary gradients for weight updates.
- Works by calculating the error contribution of each neuron and adjusting weights accordingly.
- Typically coupled with gradient descent or its variants for model training.

## Example

Calculating (dLoss/dW_layerN) by multiplying (dLoss/dOutput_layerN) and (dOutput_layerN/dW_layerN) sequentially.

## Related

[[Neural Networks]]
[[Gradient Descent]]
[[Chain Rule]]



