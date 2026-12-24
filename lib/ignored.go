package lib

import (
	"encoding/json"
	"strings"
	"sync/atomic"
)

// The shared switches set on the command line that the command being run
// does not deliver (#151): it accepts them, and says so. main sets them once,
// before the command runs, with SetParamsIgnored; nothing else needs to know.
//
// In text, the first line built - with LogWithLevel, which every line of
// every command goes through - ends with ignored=--delay,--ipv4 (one field,
// the long forms, in name order). In --json, the document has
// "params_ignored": ["--delay", "--ipv4"] at the top level, and a listener's
// first JSON line has it too. With nothing ignored, both are left out, so the
// output is what it always was.
var (
	paramsIgnored []string
	textIgnored   bool        // say it in text: not with --json, where a line may become a JSON warning
	lineSaid      atomic.Bool // the first line has said it
	eventSaid     atomic.Bool // the first listener event has said it
)

// SetParamsIgnored records what the command being run ignores; text is
// whether its output is text (no --json).
func SetParamsIgnored(names []string, text bool) {
	paramsIgnored, textIgnored = names, text
	lineSaid.Store(false)
	eventSaid.Store(false)
}

// ParamsIgnored is what SetParamsIgnored recorded: nil when nothing is ignored.
func ParamsIgnored() []string { return paramsIgnored }

// ignoredSuffix is " ignored=..." for the first line built, and "" for every
// other.
func ignoredSuffix() string {
	if !textIgnored || len(paramsIgnored) == 0 || !lineSaid.CompareAndSwap(false, true) {
		return ""
	}
	return " " + Fields("ignored", strings.Join(paramsIgnored, ","))
}

// firstEventIgnored is what a listener's event carries: the list for the
// first event, nil for the rest.
func firstEventIgnored() []string {
	if len(paramsIgnored) == 0 || !eventSaid.CompareAndSwap(false, true) {
		return nil
	}
	return paramsIgnored
}

// The JSON documents: each takes params_ignored from SetParamsIgnored unless
// the command set it itself (disk adds --keep for a device).

func (o JSONOutput) MarshalJSON() ([]byte, error) {
	type plain JSONOutput
	if o.ParamsIgnored == nil {
		o.ParamsIgnored = paramsIgnored
	}
	return json.Marshal(plain(o))
}

func (o NmapJSONOutput) MarshalJSON() ([]byte, error) {
	type plain NmapJSONOutput
	if o.ParamsIgnored == nil {
		o.ParamsIgnored = paramsIgnored
	}
	return json.Marshal(plain(o))
}

func (o LocalJSONOutput) MarshalJSON() ([]byte, error) {
	type plain LocalJSONOutput
	if o.ParamsIgnored == nil {
		o.ParamsIgnored = paramsIgnored
	}
	return json.Marshal(plain(o))
}

// The listeners print one JSON line per event: the first says it.

func (e ListenEvent) MarshalJSON() ([]byte, error) {
	type plain ListenEvent
	e.ParamsIgnored = firstEventIgnored()
	return json.Marshal(plain(e))
}

func (e HTTPListenEvent) MarshalJSON() ([]byte, error) {
	type plain HTTPListenEvent
	e.ParamsIgnored = firstEventIgnored()
	return json.Marshal(plain(e))
}

func (e SpeedTestEvent) MarshalJSON() ([]byte, error) {
	type plain SpeedTestEvent
	e.ParamsIgnored = firstEventIgnored()
	return json.Marshal(plain(e))
}
