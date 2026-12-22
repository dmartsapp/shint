# $NetBSD$

DISTNAME=	shint-4.5.2
CATEGORIES=	net
MASTER_SITES=	${MASTER_SITE_GITHUB:=dmartsapp/}
GITHUB_TAG=	v${PKGVERSION_NOREV}

MAINTAINER=	farhansabbir@dmarts.app
HOMEPAGE=	https://shint.dmarts.app/
COMMENT=	Everyday network checks in one program: ping, telnet, DNS, TLS, HTTP
LICENSE=	mit

GO_VERSION_REQD=	127
# Only shint itself: test/battery/gencert is a test helper.
GO_BUILD_PATTERN=	.

INSTALLATION_DIRS+=	share/bash-completion/completions
INSTALLATION_DIRS+=	share/fish/vendor_completions.d
INSTALLATION_DIRS+=	share/zsh/site-functions

post-install:
.for shell file in bash share/bash-completion/completions/shint fish share/fish/vendor_completions.d/shint.fish zsh share/zsh/site-functions/_shint
	${DESTDIR}${PREFIX}/bin/shint completion ${shell} > ${DESTDIR}${PREFIX}/${file}
.endfor

.include "go-modules.mk"
.include "../../lang/go/go-module.mk"
.include "../../mk/bsd.pkg.mk"
