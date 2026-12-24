//go:build linux || windows || freebsd || netbsd || openbsd

package ss

// Available says whether ss works in this build: here, it does, for any user
// - without privileges another user's process is shown as owner=hidden.
func Available() error { return nil }
