<?php
# Extra settings for the local Erenshor wiki development stack.
# This file is included from wiki-dev/LocalSettings.php after install.php creates it.

# MediaWiki:Mainpage uses {{SITENAME}}. Keep the local URL and database independent.
$wgSitename = 'Erenshor Wiki';
# The skin reserves article ad slots only in NS_MAIN.
$wgMetaNamespace = 'Erenshor_Wiki';
$wgMetaNamespaceTalk = 'Erenshor_Wiki_talk';
$wgNamespaceAliases['Erenshor_Dev_Wiki'] = NS_PROJECT;
$wgNamespaceAliases['Erenshor_Dev_Wiki_talk'] = NS_PROJECT_TALK;

# Match wiki.gg article images, including icons inside collapsed quest panels.
$wgNativeImageLazyLoading = true;

wfLoadSkin( 'Vector' );

wfLoadExtension( 'ParserFunctions' );
wfLoadExtension( 'Scribunto' );
wfLoadExtension( 'TemplateSandbox' );
wfLoadExtension( 'Gadgets' );
wfLoadExtension( 'PortableInfobox' );
wfLoadExtension( 'WikiEditor' );
wfLoadExtension( 'CodeMirror' );
wfLoadExtension( 'TemplateData' );
wfLoadExtension( 'VisualEditor' );
wfLoadExtension( 'TemplateStyles' );
wfLoadExtension( 'TemplateStylesExtender' );
# InputBox backs the create-page form on the main page. Bundled with core.
wfLoadExtension( 'InputBox' );
# Cite renders the <ref> footnotes of generated articles, as on the live wiki.
# Bundled with core.
wfLoadExtension( 'Cite' );
# Bundled with the 1.43 image. Used for guide examples, maps and category browsing.
wfLoadExtension( 'SyntaxHighlight_GeSHi' );
wfLoadExtension( 'CategoryTree' );
wfLoadExtension( 'ImageMap' );
wfLoadExtension( 'Poem' );
wfLoadExtension( 'CodeEditor' );
# NoTitle supplies __NOTITLE__ and EmbedVideo supplies <evlplayer>. Both are
# used by the main page on the live wiki, so the local preview needs them to
# render that page faithfully rather than leaking markup as literal text.
wfLoadExtension( 'NoTitle' );
wfLoadExtension( 'EmbedVideo' );


# The base image ships LuaSandbox, the engine that the live wiki runs.
$wgScribuntoDefaultEngine = 'luasandbox';

# Bulk imports must not lose their login when the parser cache fills APCu.
$wgSessionCacheType = CACHE_DB;

$wgShowExceptionDetails = true;
$wgShowDBErrorBacktrace = true;

# EmbedVideo touches the service container while registering, which MediaWiki
# 1.43 reports as deprecated. The container runs with display_errors on, so the
# notice is printed into every API response and page, corrupting both. Warnings
# and errors stay visible; only deprecations are silenced.
error_reporting( E_ALL & ~E_DEPRECATED & ~E_USER_DEPRECATED );
$wgEnableUploads = true;
$wgDefaultSkin = 'vector';
$wgVectorDefaultSkinVersion = '1';
$wgMaxArticleSize = 4096;
$wgLogos = [ '1x' => '/images/Site-logo.png' ];
$wgFavicon = '/images/Site-favicon.ico';


# Show the TemplateSandbox edit box on local template and module pages.
$wgTemplateSandboxEditNamespaces = [ NS_TEMPLATE, 828 ];

# Match the public site's editing, page hierarchy and image defaults.
$wgGroupPermissions['*']['edit'] = false;
$wgGroupPermissions['user']['edit'] = true;
$wgNamespacesWithSubpages[NS_MAIN] = true;
$wgNamespacesWithSubpages[NS_FILE] = true;
$wgNamespacesWithSubpages[NS_CATEGORY] = true;
$wgMaxUploadSize = 15 * 1024 * 1024;
$wgThumbLimits = [ 160, 240, 320 ];
$wgDefaultUserOptions['thumbsize'] = 2;
$wgDefaultUserOptions['usecodemirror'] = 1;

# Live wiki.gg serves a responsive Vector (body carries skin--responsive).
# Legacy Vector is not responsive by default, which squeezes the local content
# column to ~198px at a 390px viewport and makes mobile preview meaningless.
$wgVectorResponsive = true;

# Vector 1.43 registers the legacy skin separately from Vector 2022.
# Set its native option after skin registration, before SkinFactory reads it.
$wgHooks['SetupAfterCache'][] = static function () {
    global $wgValidSkinNames;
    $wgValidSkinNames['vector']['args'][0]['responsive'] = true;
};
