package wire

import (
	"net"
	"sync"
	"sync/atomic"
)

// Conn wraps a net.Conn and tallies every byte that crosses it in
// each direction. "listen http" (server side) measures through it, and go-net's
// web module, which "web" uses, counts the client side the same way, which is
// what makes their figures directly comparable:
// each side counts everything the HTTP layer put on / took off the
// connection - request or status line, headers and body alike, not just the
// body - so what web reports as sent is what listen http reports as
// received, and vice versa. Over TLS the count is taken on the decrypted
// side of the connection (the HTTP bytes, without TLS record overhead).
type Conn struct {
	net.Conn
	read    atomic.Int64
	written atomic.Int64

	// onClose, if set before the connection is first used, runs exactly
	// once when the connection is closed - the point at which read/written
	// are final. Used by the listen side to report a request's byte totals
	// only after net/http has finished with the connection.
	onClose   func(*Conn)
	closeOnce sync.Once
	closeErr  error

	// head is the first few bytes written to the connection: enough to read the
	// status line off a response net/http wrote by itself for a request it could
	// not parse, which never passes through a handler.
	headMu sync.Mutex
	head   []byte
}

// headBytes is how much of the start of a response Conn remembers.
const headBytes = 16

func (c *Conn) Read(p []byte) (int, error) {
	n, err := c.Conn.Read(p)
	c.read.Add(int64(n))
	return n, err
}

func (c *Conn) Write(p []byte) (int, error) {
	n, err := c.Conn.Write(p)
	c.written.Add(int64(n))
	if n > 0 {
		c.headMu.Lock()
		if room := headBytes - len(c.head); room > 0 {
			c.head = append(c.head, p[:min(n, room)]...)
		}
		c.headMu.Unlock()
	}
	return n, err
}

// firstWritten is the start of what was written to the connection (at most
// headBytes bytes).
// BytesRead and BytesWritten are what has crossed the connection so far, in
// each direction.
func (c *Conn) BytesRead() int64    { return c.read.Load() }
func (c *Conn) BytesWritten() int64 { return c.written.Load() }

// SetOnClose sets what runs once when the connection is closed.
func (c *Conn) SetOnClose(f func(*Conn)) { c.onClose = f }

// FirstWritten is the first bytes written to the connection (at most 16).
func (c *Conn) FirstWritten() []byte {
	c.headMu.Lock()
	defer c.headMu.Unlock()
	return append([]byte(nil), c.head...)
}

func (c *Conn) Close() error {
	c.closeOnce.Do(func() {
		c.closeErr = c.Conn.Close()
		if c.onClose != nil {
			c.onClose(c)
		}
	})
	return c.closeErr
}

// CloseWrite passes a half-close through to the wrapped connection. net/http
// looks for this method on the conn when it must close after leaving part of
// a request body unread (it half-closes and waits briefly so the client
// isn't handed a TCP reset instead of the response); without it the wrapper
// would silently drop that behavior.
func (c *Conn) CloseWrite() error {
	if cw, ok := c.Conn.(interface{ CloseWrite() error }); ok {
		return cw.CloseWrite()
	}
	return nil
}

// Listener wraps every accepted connection in a Conn.
type Listener struct{ net.Listener }

func (l Listener) Accept() (net.Conn, error) {
	conn, err := l.Listener.Accept()
	if err != nil {
		return nil, err
	}
	return &Conn{Conn: conn}, nil
}
