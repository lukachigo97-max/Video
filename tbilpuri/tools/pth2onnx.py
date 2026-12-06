"""Convert Real-ESRGAN SRVGGNetCompact .pth (no torch needed) to ONNX, with optional DNI blend."""
import pickle, sys, zipfile
import numpy as np
import onnx
from onnx import helper, numpy_helper, TensorProto

def load_pth(path):
    z = zipfile.ZipFile(path)
    root = z.namelist()[0].split('/')[0]
    class Storage:
        def __init__(self, key, dtype): self.key, self.dtype = key, dtype
    def rebuild(storage, offset, size, stride, *a):
        buf = np.frombuffer(z.read(f"{root}/data/{storage.key}"), dtype=storage.dtype)
        n = int(np.prod(size)) if size else 1
        arr = np.lib.stride_tricks.as_strided(buf[offset:], shape=size, strides=[s * buf.itemsize for s in stride])
        return np.array(arr[...] if size else buf[offset], copy=True)
    dt = {"FloatStorage": np.float32, "HalfStorage": np.float16}
    class U(pickle.Unpickler):
        def find_class(self, mod, name):
            if name == "_rebuild_tensor_v2": return rebuild
            if name in dt: return name
            if mod == "collections" and name == "OrderedDict":
                import collections; return collections.OrderedDict
            return super().find_class(mod, name)
        def persistent_load(self, pid):
            _, stype, key, loc, numel = pid
            return Storage(key, dt[stype])
    d = U(z.open(f"{root}/data.pkl")).load()
    return d.get("params_ema", d.get("params", d))

a = load_pth(sys.argv[1]); out = sys.argv[-1]
if len(sys.argv) == 5:  # dni: pth_a pth_b alpha out  -> alpha*a + (1-alpha)*b
    b = load_pth(sys.argv[2]); al = float(sys.argv[3])
    a = {k: al * a[k] + (1 - al) * b[k] for k in a}
keys = sorted({int(k.split('.')[1]) for k in a}, key=int)
nodes, inits = [], []
cur = "x"; scale = 4
for i in keys:
    w = a[f"body.{i}.weight"].astype(np.float32)
    if w.ndim == 4:
        inits += [numpy_helper.from_array(w, f"w{i}"), numpy_helper.from_array(a[f"body.{i}.bias"].astype(np.float32), f"b{i}")]
        nodes.append(helper.make_node("Conv", [cur, f"w{i}", f"b{i}"], [f"c{i}"], pads=[1, 1, 1, 1], kernel_shape=[3, 3])); cur = f"c{i}"
    else:
        inits.append(numpy_helper.from_array(w.reshape(-1, 1, 1), f"p{i}"))
        nodes.append(helper.make_node("PRelu", [cur, f"p{i}"], [f"a{i}"])); cur = f"a{i}"
nodes.append(helper.make_node("DepthToSpace", [cur], ["ps"], blocksize=scale, mode="CRD"))
inits.append(numpy_helper.from_array(np.array([1, 1, scale, scale], np.float32), "sc"))
nodes.append(helper.make_node("Resize", ["x", "", "sc"], ["up"], mode="nearest"))
nodes.append(helper.make_node("Add", ["ps", "up"], ["y"]))
g = helper.make_graph(nodes, "srvgg", [helper.make_tensor_value_info("x", TensorProto.FLOAT, [1, 3, None, None])],
                      [helper.make_tensor_value_info("y", TensorProto.FLOAT, [1, 3, None, None])], inits)
m = helper.make_model(g, opset_imports=[helper.make_opsetid("", 17)]); m.ir_version = 8
onnx.checker.check_model(m); onnx.save(m, out); print("ok", out, len(keys))
