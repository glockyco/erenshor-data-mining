/** Progressive enhancements for the community portal and game data guide. */
( function () {
	'use strict';

	function link( title, label ) {
		const a = document.createElement( 'a' );
		a.href = mw.util.getUrl( title );
		a.textContent = label || title;
		return a;
	}

	function showActivity( portal, data ) {
		const updates = portal.querySelector( '.ec-updates' );
		const recent = portal.querySelector( '.ec-recent' );
		if ( updates ) {
			for ( const page of data.embeddedin || [] ) {
				const row = document.createElement( 'div' );
				row.className = 'ec-task';
				row.append( link( page.title, 'Update ' + page.title ) );
				updates.append( row );
			}
		}
		if ( !recent ) {
			return;
		}
		const seen = new Set();
		for ( const change of data.recentchanges || [] ) {
			if ( !change.revid || change.bot || change.userhidden || change.user === 'WoWBot' ||
				seen.has( change.title ) || change.title === mw.config.get( 'wgPageName' ).replace( /_/g, ' ' ) ) {
				continue;
			}
			const row = document.createElement( 'div' );
			row.className = 'ec-task';
			row.append( link( change.title ), link( 'Special:Diff/' + change.revid, change.timestamp.slice( 0, 10 ) ) );
			recent.append( row );
			seen.add( change.title );
			if ( seen.size === 3 ) {
				break;
			}
		}
	}

	function copyButton( report ) {
		if ( !navigator.clipboard || !navigator.clipboard.writeText ) {
			return;
		}
		const button = document.createElement( 'button' );
		button.type = 'button';
		button.textContent = 'Copy report form';
		const status = document.createElement( 'span' );
		status.setAttribute( 'role', 'status' );
		button.addEventListener( 'click', function () {
			navigator.clipboard.writeText( report.textContent.trim() ).then( function () {
				status.textContent = 'Copied';
			}, function () {
				status.textContent = 'Select the form above to copy it manually.';
			} );
		} );
		report.after( button, status );
	}

	const initialized = new WeakSet();
	mw.hook( 'wikipage.content' ).add( function ( $content ) {
		$content.find( '.ec-portal, .ec-report' ).each( function () {
			if ( initialized.has( this ) ) {
				return;
			}
			initialized.add( this );
			if ( this.classList.contains( 'ec-report' ) ) {
				copyButton( this );
				return;
			}
			const portal = this;
			mw.loader.using( [ 'ext.gadget.erenshor-api', 'mediawiki.util' ] ).then( function () {
				return mw.libs.erenshorApi.get( new mw.Api(), {
					action: 'query', formatversion: 2,
					list: 'recentchanges|embeddedin',
					rcnamespace: 0, rcshow: '!bot', rctype: 'edit|new', rclimit: 30,
					rcprop: 'title|ids|timestamp|flags|user',
					eititle: 'Template:Update', einamespace: 0, eilimit: 3
				} );
			} ).then( function ( response ) {
				showActivity( portal, response.query );
			} ).catch( function ( error ) {
				mw.log.warn( 'Contributor activity unavailable', error );
			} );
		} );
	} );
}() );
