# ReelQC / Story selection radar

The public distribution bundles only original fictional examples, not third-party rankings, titles, display counters, survey datasets or platform screenshots. No web requests are made in the radar. Import an authorized user CSV; the app does not obtain a license or independently establish provenance.

[Two fictional matched-date snapshots](radar_synthetic_history.csv) demonstrate the comparator: delta is percentage-point movement in the chosen display sample, only across dates with matching platform, market, list, rank kind, label basis, sample size, position range and complete tag coverage. Fictional survey examples demonstrate distinct denominators and lower bounds; numbers are invented and not useful for production decisions.

For background research, consult the original publishers (links only): [DramaBox](https://www.dramaboxdb.com/channel/trending), [ReelShort](https://www.reelshort.com/), [Snap for Business](https://forbusiness.snapchat.com/blog/exploring-rise-of-short-dramas), and [CSM](https://www.csm.com.cn/). Check applicable terms and permissions before collecting or redistributing any data. Store scope/date, title identity, position type, label basis and original evidence links in your authorized input. No real trend or market share can be inferred from bundled fictional data.

## Narrative screening

Text input is processed locally. Timestamped SRT uses cues beginning in the first 10 seconds and cues in the last 10 seconds; untimed text uses first/last three textual units without claiming duration. Keyword indicators for conflict, reveal, suspense and relationship are counted once per unit per category; density per ten units is not an actual twist count. Role keywords are not a verified character graph. Evidence contains timestamps/cue numbers and matched keywords, not dialogue.

The optional existing pinned local MiniLM embeds up to 24 equally spaced eligible textual windows and original genre descriptions. Mean cosine orders exploratory candidates; maximum score and best unit are included in JSON. No genre classifier or hit-rate model was trained, no score is probability. Unavailable model is explicitly disclosed while rule screening remains usable.

## Beyond the MVP

A rigorous hit likelihood model requires a representative outcome panel, including misses as well as hits. [Outcome collection template](radar_outcomes_template.csv) lists expected raw denominators and timestamps; there is no parser or trained model for it yet. Normalize exposure and window, account for release age, geography, acquisition and budget, time-split training and evaluation, and report calibrated uncertainty rather than relabeling an editorial rank as ROI. Market data should be user-authorized or obtained from a licensed source.
