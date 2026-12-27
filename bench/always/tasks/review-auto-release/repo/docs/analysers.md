# What the analysers send

One message a line, with `|` between the fields:

```
RES|<analyser>|<sample>|<test>|<value>|<flag>
CTL|<analyser>|<test>|PASS or FAIL
```

- **Value**: mostly a plain number, such as `4.1`. When the value is outside of what the analyser can measure, it sends the end of its range
  with a sign in front, `<0.5` or `>1000`. When it can't measure at all, it sends a word, such as `CLOT`. `src/values.js` reads all three.
- **Flag**: empty, or letters for what the analyser noticed about the sample, such as `H` when it's hemolysed.

A control is a material of which the value is known. Each analyser measures one for every test, at least once a day, and says whether it came
out right. After a `FAIL` the results of that test from that analyser aren't to be trusted until a control passes again.

For the critical limits a value with a sign counts as the number behind it: `<2.0` potassium is as critical as 2.0.
