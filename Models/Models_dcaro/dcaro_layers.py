from tensorflow.keras.layers import Layer      
from tensorflow.keras import initializers
from tensorflow.keras.saving import register_keras_serializable

@register_keras_serializable(package="Custom", name="PositionalEmbedding")
class PositionalEmbedding(Layer):
    def build(self, input_shape):
        seq_len, d_model = input_shape[1], input_shape[2]
        self.pos_emb = self.add_weight(
            name="pos_emb",
            shape=(seq_len, d_model),
            initializer=initializers.RandomNormal(stddev=0.02),
            trainable=True
        )
        super().build(input_shape)

    def call(self, x):
        return x + self.pos_emb

    def compute_output_shape(self, input_shape):
        return input_shape