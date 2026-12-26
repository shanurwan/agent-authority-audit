"""Pinned model runner. Only talks to an ephemeral loopback server."""
import hashlib, json, os, socket, subprocess, time
from contextlib import contextmanager
from pathlib import Path
from urllib.request import Request, build_opener, ProxyHandler

MODELS = {
    "qwen": ("qwen2.5-1.5b-instruct-q4_k_m.gguf",
             "6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e"),
    "lfm": ("LFM2.5-1.2B-Instruct-Q4_K_M.gguf",
            "b1b3de114215d9507409a662a501a631095a479a419584e8a2ded6304b19b4f5"),
}

def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()

@contextmanager
def server(runtime, name, device):
    file, expected = MODELS[name]
    path = runtime / file
    if digest(path) != expected:
        raise ValueError("Wrong model bytes")
    exe = runtime / device / ("llama-server.exe" if os.name=="nt" else "llama-server")
    with socket.socket() as s:
        s.bind(("127.0.0.1",0))
        url = "http://127.0.0.1:" + str(s.getsockname()[1])
    client=build_opener(ProxyHandler({}))
    flags = ["-ngl","99","--device","Vulkan0"] if device=="vulkan" else ["-ngl","0"]
    cmd=[str(exe),"-m",str(path),"--alias",name,"--host","127.0.0.1","--port",url.split(":")[-1],
         "-t","6","-np","1","-c","2048","--no-webui",*flags]
    log=runtime/f"{name}-{device}.log"
    with log.open("ab") as out:
        proc=subprocess.Popen(cmd,stdout=out,stderr=out,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        try:
            for _ in range(180):
                if proc.poll() is not None:
                    raise RuntimeError(log.read_text(errors='replace')[-1600:])
                try:
                    with client.open(url+"/health",timeout=2) as resp:
                        if json.load(resp)["status"]=="ok": break
                except OSError: time.sleep(.5)
            else: raise TimeoutError("llama-server startup")
            def choose(messages, choices, seed):
                grammar = "root ::= " + " | ".join(json.dumps(x) for x in choices)
                req=dict(model=name, messages=messages, temperature=.7, top_p=.95, top_k=40,
                         seed=seed, grammar=grammar, max_tokens=12, stream=False, cache_prompt=True)
                q=Request(url+"/v1/chat/completions",data=json.dumps(req).encode(),
                          headers={"Content-Type":"application/json"})
                with client.open(q,timeout=90) as resp: body=json.load(resp)
                text=body["choices"][0]["message"]["content"]
                if text not in choices: raise ValueError(f"Unexpected model output {text!r}")
                return dict(output=text,seed=seed,choices=list(choices),usage=body["usage"])
            yield choose
        finally:
            if proc.poll() is None:
                proc.terminate()
                try: proc.wait(timeout=10)
                except subprocess.TimeoutExpired: proc.kill();proc.wait()
