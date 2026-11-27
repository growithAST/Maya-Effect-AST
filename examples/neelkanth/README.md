# Example: "Why is Shiva's throat blue?" (≈23 s)

Hindi voice-over script (record it yourself):

```
शिव का गला नीला क्यों है?
समुद्र मंथन में देव और असुर अमृत ढूंढ रहे थे।
पर सबसे पहले निकला हलाहल विष।
पूरी सृष्टि जलने लगी।
तब शिव ने वो विष पी लिया।
पार्वती ने उनका गला थाम लिया, और विष वहीं रुक गया।
इसलिए वो नीलकंठ कहलाए।
ऐसी ही और कहानियों के लिए सब्सक्राइब करें।
```

Try it without a voice (silent animation check):

    python scripts/mreel.py init ~/maya-test --aspect 9:16
    copy examples/neelkanth/plan.json to ~/maya-test/plan.json
    python scripts/mreel.py build ~/maya-test
    python scripts/mreel.py storyboard ~/maya-test

With your recording: run `mreel.py transcribe ~/maya-test my_voice.m4a` first. Then fix the card word ranges (`"w"`) using `work/words_index.txt`.
