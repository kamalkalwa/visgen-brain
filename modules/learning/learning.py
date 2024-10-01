# learning.py
from sklearn.neural_network import MLPClassifier
from sklearn.neural_network import MLPRegressor
import tensorflow as tf
from tensorflow import keras

class LearningModule:
    def __init__(self):
        self.classification_model = MLPClassifier()
        self.regression_model = MLPRegressor()
        self.reinforcement_learning_model = keras.Sequential([
            keras.layers.Dense(64, activation='relu', input_shape=(4,)),
            keras.layers.Dense(64, activation='relu'),
            keras.layers.Dense(2)
        ])
        self.reinforcement_learning_model.compile(optimizer='adam', loss='mse')

    def train_classification(self, X, y):
        self.classification_model.fit(X, y)

    def predict_classification(self, X):
        return self.classification_model.predict(X)

    def train_regression(self, X, y):
        self.regression_model.fit(X, y)

    def predict_regression(self, X):
        return self.regression_model.predict(X)

    def train_reinforcement_learning(self, state, action, reward, next_state, done):
        target = reward
        if not done:
            target = (reward + 0.95 * np.amax(self.reinforcement_learning_model.predict(next_state)[0]))
        target_f = self.reinforcement_learning_model.predict(state)
        target_f[0][action] = target
        self.reinforcement_learning_model.fit(state, target_f, epochs=1, verbose=0)

    def predict_reinforcement_learning(self, state):
        return np.argmax(self.reinforcement_learning_model.predict(state)[0])