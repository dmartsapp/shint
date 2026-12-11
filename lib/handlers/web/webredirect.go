package web

import (
	"crypto/tls"
)

// A request's credentials go no further than the origin they were given for
// (#98). A client certificate (--cert) is offered to any server that asks for
// one, and the headers given with -H travel with every request: net/http drops
// Authorization and Cookie when a redirect changes host, but forwards an
// X-API-Key as it is. So a request that carries either does not follow a
// redirect to another origin - the redirect is the response, and the run says
// why. A request without credentials follows redirects as before, up to 10.

// credentialsOf names what a request carries that must stay with its origin,
// or "" when it carries nothing of the kind.
func credentialsOf(tlsConfig *tls.Config, headers []string) string {
	cert := tlsConfig != nil && len(tlsConfig.Certificates) > 0
	switch {
	case cert && len(headers) > 0:
		return "a client certificate and headers given with -H"
	case cert:
		return "a client certificate"
	case len(headers) > 0:
		return "headers given with -H"
	}
	return ""
}

// notFollowedReason says why a redirect was not followed.
func notFollowedReason(credentials string) string {
	return "another origin, and the request carries " + credentials
}
