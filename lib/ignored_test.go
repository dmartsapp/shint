package lib

import (
	"encoding/json"
	"strings"
	"testing"
)

// #151: the first line built names what is ignored, and no other line; the
// JSON documents carry it, unless the command set its own; a listener's first
// event alone; nothing at all when nothing is ignored.
func TestParamsIgnoredAreSaidOnceInTextAndInEveryDocument(t *testing.T) {
	t.Cleanup(func() { SetParamsIgnored(nil, false) })

	SetParamsIgnored([]string{"--delay", "--ipv4"}, true)
	first, second := LogWithLevel("x", LevelOK, "one"), LogWithLevel("x", LevelOK, "two")
	if !strings.HasSuffix(first, " one ignored=--delay,--ipv4") || strings.Contains(second, "ignored=") {
		t.Errorf("lines:\n%s\n%s", first, second)
	}
	if strings.Contains(LogToStderr("x", LevelWarn, "notice"), "ignored=") {
		t.Error("a stderr line said it")
	}

	for _, doc := range []any{JSONOutput{}, NmapJSONOutput{}, LocalJSONOutput{}, &JSONOutput{}} {
		b, _ := json.Marshal(doc)
		if !strings.Contains(string(b), `"params_ignored":["--delay","--ipv4"]`) {
			t.Errorf("%T: %s", doc, b)
		}
	}
	b, _ := json.MarshalIndent(LocalJSONOutput{ParamsIgnored: []string{"--keep"}}, "", "  ")
	if !strings.Contains(string(b), `"params_ignored": [`+"\n    \"--keep\"") || strings.Contains(string(b), "--delay") {
		t.Errorf("a command's own list was not kept, or MarshalIndent lost its indent:\n%s", b)
	}

	e1, _ := json.Marshal(ListenEvent{})
	e2, _ := json.Marshal(ListenEvent{})
	h, _ := json.Marshal(HTTPListenEvent{})
	if !strings.Contains(string(e1), "params_ignored") || strings.Contains(string(e2), "params_ignored") || strings.Contains(string(h), "params_ignored") {
		t.Errorf("events: %s %s %s - only the first should say it", e1, e2, h)
	}

	// With --json the lines say nothing: one may become a JSON warning.
	SetParamsIgnored([]string{"--delay"}, false)
	if strings.Contains(LogWithLevel("x", LevelWarn, "w"), "ignored=") {
		t.Error("a line said it with --json")
	}

	SetParamsIgnored(nil, true)
	b, _ = json.Marshal(JSONOutput{})
	if strings.Contains(LogWithLevel("x", LevelOK, "one"), "ignored") || strings.Contains(string(b), "params_ignored") {
		t.Errorf("said with nothing ignored: %s", b)
	}
}
