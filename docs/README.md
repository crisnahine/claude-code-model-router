<!-- Page head, written by tools/docs_assets.py: edit PAGES in tools/docs_pages.py, then run it. -->
<p align="center"><a href="../README.md">Model Router</a> &nbsp;&middot;&nbsp; Next: <a href="GUIDE.md">Guide</a></p>
<!-- End of page head. -->

# Model Router documentation

Model Router is a Claude Code plugin. On the default settings of [most accounts](GUIDE.md#session-routing) it runs ordinary requests on Sonnet and keeps Opus for hard work. It also helps Claude choose a model for each agent, inside the limits you set. New here? Start with the [README](../README.md) and the [questions](FAQ.md). For what it costs and solves, read [the newest benchmark](BENCHMARK_OPUS_5.6.md).

<!-- Cards, written by tools/docs_assets.py from PAGES in tools/docs_pages.py. -->
<table>
<tr><th colspan="2" align="left">Start here<br><sub>What it is, and the questions people ask first.</sub></th></tr>
<tr>
<td width="50%" valign="top"><a href="../README.md"><b>Model Router</b></a><br>What does it do, and how do I install it?</td>
<td width="50%" valign="top"><a href="GUIDE.md"><b>Guide</b></a><br>How do I configure it for my setup?</td>
</tr>
<tr>
<td width="50%" valign="top"><a href="FAQ.md"><b>Questions</b></a><br>What is Model Router, and who picks the model?</td>
<td width="50%"></td>
</tr>
<tr><th colspan="2" align="left">How it works<br><sub>How it is built, its words, whom it trusts, and what it costs to run.</sub></th></tr>
<tr>
<td width="50%" valign="top"><a href="ARCHITECTURE.md"><b>Architecture</b></a><br>How is it built, and how does it decide a call?</td>
<td width="50%" valign="top"><a href="STRATEGY.md"><b>Strategy</b></a><br>Which design won, and what may not change without a new round?</td>
</tr>
<tr>
<td width="50%" valign="top"><a href="GLOSSARY.md"><b>Glossary</b></a><br>What do call, level, pick and redo mean?</td>
<td width="50%" valign="top"><a href="SECURITY.md"><b>Security</b></a><br>What does it store, and who can steer it?</td>
</tr>
<tr>
<td width="50%" valign="top"><a href="PERFORMANCE.md"><b>Performance</b></a><br>What does it cost in time, disk and context?</td>
<td width="50%"></td>
</tr>
<tr><th colspan="2" align="left">Evidence<br><sub>What it follows, and what was measured and tested.</sub></th></tr>
<tr>
<td width="50%" valign="top"><a href="CLAUDE_CODE_DOCS.md"><b>Built on the docs</b></a><br>Which Claude Code docs does it follow, and where?</td>
<td width="50%" valign="top"><a href="BENCHMARKS.md"><b>Benchmarks</b></a><br>How is it measured against Claude Code without it?</td>
</tr>
<tr>
<td width="50%" valign="top"><a href="BENCHMARK_SETTINGS_2026-12.md"><b>Benchmark of the settings</b></a><br>Which settings are best, alone and together?</td>
<td width="50%" valign="top"><a href="BENCHMARK_OPUS_5.6.md"><b>Benchmark on Opus 5.6</b></a><br>What did requests cost with session routing?</td>
</tr>
<tr>
<td width="50%" valign="top"><a href="BENCHMARK_OPUS_5.6_2026-12-26.md"><b>Benchmark on Opus 5.6, 26 December 2026</b></a><br>What did everyday requests cost with session routing?</td>
<td width="50%" valign="top"><a href="BENCHMARK_FABLE_5.2_AND_OPUS_5.6_2026-12.md"><b>Benchmark on Fable 5.2 and Opus 5.6, December 2026</b></a><br>What did work with agents cost, and was it solved?</td>
</tr>
<tr>
<td width="50%" valign="top"><a href="BENCHMARK_FABLE_5.2.md"><b>Benchmark on Fable 5.2</b></a><br>What did work with agents cost in a Fable session?</td>
<td width="50%" valign="top"><a href="BENCHMARK_0.3.1.md"><b>Benchmark of 0.3.1</b></a><br>What did tasks cost with 0.3.1 and without it?</td>
</tr>
<tr>
<td width="50%" valign="top"><a href="LATE_ANSWERS.md"><b>Late answers</b></a><br>Does Sonnet stay right late in a long conversation?</td>
<td width="50%" valign="top"><a href="TESTING.md"><b>Testing</b></a><br>Which checks gate a change, and how do I run them?</td>
</tr>
<tr><th colspan="2" align="left">The project<br><sub>What changed, and how to take part.</sub></th></tr>
<tr>
<td width="50%" valign="top"><a href="../CHANGELOG.md"><b>Changelog</b></a><br>What is in each release?</td>
<td width="50%" valign="top"><a href="../CONTRIBUTING.md"><b>Contributing</b></a><br>How does a change get merged?</td>
</tr>
<tr>
<td width="50%" valign="top"><a href="RELEASING.md"><b>Releasing</b></a><br>How is a release cut, step by step?</td>
<td width="50%"></td>
</tr>
</table>
<!-- End of cards. -->

Before you change the code, read [the strategy](STRATEGY.md) and [the short rules](../CLAUDE.md).

Also: the [code of conduct](../CODE_OF_CONDUCT.md) and the [license](../LICENSE), Apache-2.0.
