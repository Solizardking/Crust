# Pictures for the factory

Drafts for the owner to look at. **Nothing here was posted.**

| File | Size | For |
|---|---|---|
| `poster-4x5` | 1600 × 2000 | The main poster |
| `banner-16x9` | 1920 × 1080 | A launch banner |
| `card-1x1` | 1600 × 1600 | A post on X |
| `mobile-hero` | 1080 × 1600 | The top of a page on a phone |
| `pipeline` | 1920 × 900 | The five steps |
| `receipt-explained` | 1600 × 1200 | What the author ran, and what somebody else did |
| `line-foundry`, `-library`, `-validator`, `-percolator`, `-crust402`, `-mcp` | 1200 × 675 | One card for each line |

Each is an `.svg` to edit and a `.webp` to use. The words for people who cannot see them are in `manifest.json`, with the license and the source of every number.

```bash
python3 make.py            # draws the .svg files again
node render.cjs --png      # makes .webp and .png, with Playwright and the fonts of the site
```

The `.svg` files name the fonts Inter and JetBrains Mono. Without them another font is shown, so use the `.webp`, or install the fonts first.

## Film, 58 seconds

The film is a recording of the Proof Foundry on this machine. Nothing in it is a mock-up. Waiting was cut, and the film says so. It is not in the repository. Its SHA-256 is
`356120f386bf2bb50ee6b4635cd40f22bb6d19f05825e5b44ea9493f2fdc7b70`.

For a cut with voice, this is the order:

| Seconds | Picture | Words |
|---|---|---|
| 0–6 | `banner-16x9` | Don't trust the developer. Verify the software. |
| 6–14 | The factory page. Pick "Counter" | Pick a small program. These are its rules, in plain words. |
| 14–22 | Terminal: `tools/factory.py make counter my-counter` | Build it twice. The bytes must be the same. |
| 22–32 | The rules appear as proved | Fourteen rules, for every input, on the compiled bytes. |
| 32–40 | The replay | Six thousand calls beside a second model. No difference. |
| 40–48 | `receipt-explained` | So far only the author ran these files. Nobody else has yet. |
| 48–58 | Terminal: `tools/factory.py check my-counter`, then `card-1x1` | Run it yourself, and tell us what was different. |

## Draft post

> The Solana Software Factory 🦞
>
> Pick a small program. See how it was built, which rules were proved, and how it ran. Then check every file yourself.
>
> 25 programs. Nobody else has repeated these exact files yet. Want to be the first?
>
> Thanks to TANGJIE-0212, who proved an earlier build of one on a Mac.
>
> crust.trade

It waits for three things: the page is public, the owner said yes, and the numbers were read again on that day.

Stars, forks and workflow runs are left out. They say nothing about whether a program works, and a workflow run is not a pass.
