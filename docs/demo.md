# Release checklist

A page with **bold**, *italic*, ==highlighted== and `code` text, a [link](https://github.com/j-raghavan/mdv),
H<sub>2</sub>O, <kbd>Ctrl</kbd>+<kbd>C</kbd> and $\frac{a+b}{2}$. :rocket:

> [!TIP]
> Press `q` to leave the pager.

- [x] Write the tests
- [ ] Push the tag

| Step | Command | Minutes |
|:--|:--|--:|
| Test | `uv run pytest` | 1 |
| Tag | `git tag v0.2.0` | 1 |

```python
def greet(name: str) -> str:
    return f"Hello, {name}!"  # says hello
```

```mermaid
graph LR
  A[Push tag] --> B{Tests pass?}
  B -->|yes| C[Publish]
  B -->|no| D[Fix]
```
