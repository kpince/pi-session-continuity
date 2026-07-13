# Rollbacks

## Remove the package

```bash
pi remove git:github.com/kpince/pi-session-continuity
rm -f ~/.local/bin/pi-recall
```

Optionally remove the generated index:

```bash
rm -rf ~/.pi/agent/session-continuity
```
