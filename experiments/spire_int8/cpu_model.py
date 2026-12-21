"""Batch-one CPU inference for already encoded SpireNet frames."""
import numpy as np
import onnxruntime as rt

OUTPUTS=('win','scores','logits','value','floors_pred','hp_pred')

def options():
    o=rt.SessionOptions()
    o.intra_op_num_threads=1
    o.enable_mem_reuse=False
    o.graph_optimization_level=rt.GraphOptimizationLevel.ORT_DISABLE_ALL
    return o

class Model:
    def __init__(self,path):
        source=str(path)
        if source.endswith('.g32'):
            from g32 import unpack
            source=unpack(path)
        self.session=rt.InferenceSession(source,options(),providers=['CPUExecutionProvider'])
        if tuple(x.name for x in self.session.get_outputs())!=OUTPUTS:
            raise ValueError("Expected six SpireNet outputs")
        self.inputs=tuple(x.name for x in self.session.get_inputs())

    def predict(self,batch):
        vals=self.session.run(None,{k:batch[k] for k in self.inputs})
        out=dict(zip(OUTPUTS,vals))
        logits=out['logits']
        mask=batch['act_mask']
        if logits.shape!=mask.shape or mask.shape[0]!=1:
            raise ValueError("Unexpected action dimensions")
        if any(not np.isfinite(out[k]).all() for k in OUTPUTS if k!='logits'):
            raise ValueError("Nonfinite prediction")
        if np.isnan(logits).any() or np.isposinf(logits).any():
            raise ValueError("Invalid action scores")
        legal=np.isfinite(logits)&mask
        if not legal.any():
            raise ValueError("No legal action")
        weights=np.zeros_like(logits)
        weights[legal]=np.exp(logits[legal]-logits[legal].max())
        out['probabilities']=weights/weights.sum()
        return out
