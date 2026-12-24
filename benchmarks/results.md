# Offline measurements

Load is a fresh server load. Context runs are warm, in increasing order. RSS is sampled server memory. Swap and pressure are system-wide.

|Model|Load s|Peak RSS GiB|Peak footprint GiB|Peak swap MiB|Pressure|Passed checks|
|---|---:|---:|---:|---:|---:|---|
|qwen|4.364|28.97|33.35|0|1|conversation, multi-turn, instructions, math, knowledge, code, json, tool, image, pi_chat, pi_read|
|muse|3.338|19.62|21.34|0|1|conversation, multi-turn, instructions, math, knowledge, code, json, tool, image, pi_chat, pi_read|
|oss|10.677|43.58|61.29|0|1|conversation, multi-turn, instructions, math, knowledge, code, json, tool, pi_chat, pi_read|

|Model|Target|Actual prompt|TTFT s|Prompt tok/s|Output tok/s|Recall|
|---|---:|---:|---:|---:|---:|---|
|qwen|1024|1004|0.992|831.35|73.68|True|
|qwen|4096|4076|3.933|991.33|73.9|True|
|qwen|16384|16365|17.435|929.04|66.64|True|
|qwen|32768|32285|35.594|902.74|65.85|True|
|muse|1024|1111|8.07|142.52|12.61|True|
|muse|4096|4182|26.86|157.07|12.51|True|
|muse|16384|16470|113.413|145.6|9.9|True|
|muse|32768|32391|225.451|143.87|12.09|True|
|oss|1024|1033|2.02|411.66|39.58|True|
|oss|4096|4104|10.095|387.56|30.09|True|
|oss|16384|16392|45.406|356.67|27.4|True|
|oss|32768|32313|99.282|323.57|27.87|True|
