import subprocess

r = subprocess.run(
    ["npx", "codex", "exec", "say hello"],
    capture_output=True,
    text=True,
    shell=True  # Necesario en Windows para ejecutar comandos npm
)

if r.returncode == 0:
    print(r.stdout)
else:
    print(f"Error (código {r.returncode}):")
    print(r.stderr)
