# What goes over the line

A connection sends and gets lines of text. The first line says who is there.

## Crews

    HELLO SG-41

From then on:

| The tablet sends | It means |
| :-- | :-- |
| `TURN 3.5` | We want to land, and the hoist has to lift 3.5 tonnes |
| `TURN 3.5 LIVE` | The same with live catch |
| `DONE` | We have landed. The turn is over |
| `LEAVE` | We don't want to wait any more, or we stop landing |

| It gets | It means |
| :-- | :-- |
| `GO north` | Go under the hoist north |
| `NO heavy`, `NO already`, `NO closed`, `NO late` | There is no turn, for the reason that `errors.py` has with each error |
| `NO unclear` | Quaydesk doesn't understand the line |
| `BYE` | The turn is over, or the place in the line is given up |

A connection that breaks off is a `LEAVE`. A crew that waits for more than three hours gets `NO late` and can ask again.

## The engineer

    HELLO engineer

| The engineer gets or sends | It means |
| :-- | :-- |
| gets `INSPECT north` | Please inspect the hoist north |
| sends `GOOD north` | It's in order |
| sends `BROKEN north` | It isn't. Nobody gets it until it is repaired |
| sends `REPAIRED north` | It works again |
