"""Use PyTorch audio attention for single-GPU InfiniteTalk."""
import torch.nn.functional as F
import xformers.ops


def audio_attention(query, key, value, attn_bias=None, op=None):
    if attn_bias is not None:
        return xformers.ops.memory_efficient_attention(query, key, value, attn_bias=attn_bias, op=op)
    return F.scaled_dot_product_attention(
        query.transpose(1, 2), key.transpose(1, 2), value.transpose(1, 2)
    ).transpose(1, 2)
