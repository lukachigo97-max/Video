import sys, wave, numpy as np, onnxruntime as ort
M = sys.argv[1]; src_p, ref_p, out_p = sys.argv[2:5]
excl = [(21.6, 22.7)]  # don't let the wrong word into the matching set
def load(p):
    w = wave.open(p); a = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768
    return a
so = ort.SessionOptions(); so.intra_op_num_threads = 4
enc = ort.InferenceSession(f"{M}/wavlm_layer6.onnx", so)
voc = ort.InferenceSession(f"{M}/hifigan_knnvc.onnx", so)
def feats(a):
    out = []
    step = 16000 * 20  # 20 s chunks
    for i in range(0, len(a), step):
        x = a[i:i + step]
        if len(x) < 1600: break
        out.append(enc.run(None, {"input_values": x[None].astype(np.float32)})[0][0])
    return np.concatenate(out)
ref = load(ref_p)
# drop excluded region and long silences from the reference
keep = np.ones(len(ref), bool)
for s, e in excl: keep[int(s*16000):int(e*16000)] = False
ref = ref[keep]
R = feats(ref)                          # (N, 1024), 50 fps
rms = np.array([np.sqrt((ref[i*320:(i+1)*320]**2).mean()) for i in range(len(R))])
R = R[20*np.log10(rms+1e-9) > -48]      # voiced-ish frames only
S = feats(load(src_p))
def nrm(x): return x / np.linalg.norm(x, axis=1, keepdims=True)
sim = nrm(S) @ nrm(R).T
k = 4
idx = np.argsort(-sim, axis=1)[:, :k]
conv = R[idx].mean(1)                   # (T, 1024)
wav = voc.run(None, {"features": conv.T[None].astype(np.float32)})[0][0, 0]
wav = wav / max(1e-6, np.abs(wav).max()) * 0.6
w = wave.open(out_p, "wb"); w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000)
w.writeframes((wav * 32767).astype(np.int16).tobytes()); w.close()
print("ref frames", len(R), "src frames", len(S), "->", out_p, len(wav)/16000, "s")
