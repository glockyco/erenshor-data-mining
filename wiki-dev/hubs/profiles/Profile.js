( function () {
 'use strict';
 function button( label ) {
  const b = document.createElement( 'button' );
  b.type = 'button';
  b.textContent = label;
  return b;
 }
 function portraits( card ) {
  const photos = Array.from( card.querySelectorAll( '.cp-photo' ) );
  if ( photos.length < 2 ) return;
  const tabs = document.createElement( 'div' );
  tabs.className = 'cp-tabs';
  const choices = photos.map( photo => button( photo.dataset.label ) );
  function show( index ) {
   photos.forEach( ( photo, i ) => {
    photo.classList.toggle( 'cp-hidden', i !== index );
    choices[ i ].setAttribute( 'aria-pressed', String( i === index ) );
   } );
  }
  choices.forEach( ( choice, i ) => {
   choice.onclick = () => show( i );
   tabs.append( choice );
  } );
  photos[ photos.length - 1 ].after( tabs );
  show( 0 );
 }
 // Keep pins in the original coordinate system when magnifying crowded maps.
 function magnifier( area ) {
  const zone = area.nextElementSibling.textContent;
  const toggle = button( 'Enlarge map' );
  toggle.className = 'cp-magnify';
  toggle.setAttribute( 'aria-expanded', 'false' );
  toggle.setAttribute( 'aria-label', 'Enlarge map of ' + zone );
  const canvas = document.createElement( 'div' );
  canvas.className = 'cp-canvas';
  toggle.onclick = () => {
   const zoom = !canvas.parentElement;
   if ( zoom ) {
    canvas.append( ...area.childNodes );
    area.append( canvas );
    area.tabIndex = 0;
    area.setAttribute( 'role', 'region' );
    area.setAttribute( 'aria-label', zone + ' spawn map. Scroll to explore.' );
    // A map's centre may be empty. Choose the pin-centred view containing the most sites.
    const sites = Array.from( canvas.querySelectorAll( '.cp-pin' ), pin => [ pin.offsetLeft, pin.offsetTop ] );
    const w = area.clientWidth, h = area.clientHeight;
    let best = 0;
    for ( const [ x, y ] of sites ) {
     const left = Math.max( 0, Math.min( x - w / 2, canvas.offsetWidth - w ) );
     const top = Math.max( 0, Math.min( y - h / 2, canvas.offsetHeight - h ) );
     const count = sites.filter( ( [ px, py ] ) =>
      px >= left + 4 && px <= left + w - 4 && py >= top + 4 && py <= top + h - 4
     ).length;
     if ( count > best ) {
      best = count;
      area.scrollLeft = left;
      area.scrollTop = top;
     }
    }
   } else {
    canvas.replaceWith( ...canvas.childNodes );
    area.removeAttribute( 'tabindex' );
    area.removeAttribute( 'role' );
    area.removeAttribute( 'aria-label' );
   }
   toggle.textContent = zoom ? 'Fit map' : 'Enlarge map';
   toggle.setAttribute( 'aria-label', toggle.textContent + ' of ' + zone );
   toggle.setAttribute( 'aria-expanded', String( zoom ) );
  };
  area.before( toggle );
 }
 function loot( table ) {
  const rows = Array.from( table.tBodies[ 0 ].rows ).filter( row => row.cells[ 0 ].tagName === 'TD' );
  if ( rows.length < 10 || rows.some( row => !row.dataset.group ) ) return;
  const groups = new Map();
  const compact = document.createElement( 'div' );
  compact.className = 'cp-compact';
  const toggle = button( 'Show sortable list' );
  toggle.className = 'cp-switch';
  table.before( toggle, compact );
  for ( const row of rows ) {
   if ( groups.has( row.dataset.group ) ) continue;
   const group = document.createElement( 'div' );
   group.className = 'cp-group';
   const chance = document.createElement( 'strong' );
   chance.textContent = row.cells[ 1 ].textContent;
   const items = document.createElement( 'div' );
   items.className = 'cp-items';
   group.append( chance, items );
   compact.append( group );
   groups.set( row.dataset.group, items );
  }
  function display( grouped ) {
   // Move the original cells' contents so footnotes and tooltip bindings stay unique.
   for ( const row of rows ) {
    const item = grouped ? row.querySelector( '.cp-item' ) : row.profileItem;
    row.profileItem = item;
    ( grouped ? groups.get( row.dataset.group ) : row.cells[ 0 ] ).append( item );
   }
   table.classList.toggle( 'cp-hidden', grouped );
   compact.classList.toggle( 'cp-hidden', !grouped );
   toggle.textContent = grouped ? 'Show sortable list' : 'Group by chance';
  }
  toggle.onclick = () => display( !table.classList.contains( 'cp-hidden' ) );
  display( true );
 }
 function disclosure( panel, label, always ) {
  const fold = button( label );
  fold.className = always ? 'cp-fold cp-always' : 'cp-fold';
  panel.before( fold );
  function expand( open ) {
   fold.setAttribute( 'aria-expanded', String( open ) );
   fold.textContent = ( open ? '▾ ' : '▸ ' ) + label;
   panel.classList.toggle( 'cp-closed', !open );
  }
  fold.onclick = () => expand( panel.classList.contains( 'cp-closed' ) );
  expand( false );
 }
 mw.hook( 'wikipage.content' ).add( $content => {
  $content.find( '.cp-source-extra' ).each( function () {
   if ( !this.parentElement.querySelector( '.cp-fold' ) ) {
    disclosure( this, this.dataset.label, true );
   }
  } );
  $content.find( '.cp-quest-card' ).each( function () {
   const panel = this.querySelector( '.cp-quest-details' );
   if ( panel && panel.children.length && !this.querySelector( '.cp-fold' ) ) {
    disclosure( panel, 'Quest details', false );
   }
  } );
  $content.find( '.cp-profile' ).each( function () {
   const card = this.querySelector( '.cp-card' );
   if ( !card || card.dataset.ready ) return;
   card.dataset.ready = '1';
   portraits( card );
   const npc = card.querySelector( '.cp-npc-combat' );
   const extra = card.querySelector( '.cp-extra' );
   const maps = this.querySelector( '.cp-areas' );
   if ( maps && maps.children.length > 3 ) {
    const choices = Array.from( maps.children );
    const label = document.createElement( 'label' );
    label.className = 'cp-map-choice';
    label.textContent = 'Spawn map ';
    const select = document.createElement( 'select' );
    choices.forEach( area => {
     const option = document.createElement( 'option' );
     option.textContent = area.querySelector( '.cp-area + a' ).textContent;
     select.appendChild( option );
    } );
    function showMap() {
     choices.forEach( ( area, index ) => area.classList.toggle( 'cp-hidden', index !== select.selectedIndex ) );
    }
    label.appendChild( select );
    maps.before( label );
    maps.classList.add( 'cp-selected-area' );
    select.onchange = showMap;
    showMap();
   }
   if ( maps ) maps.querySelectorAll( '.cp-dense' ).forEach( magnifier );
   if ( npc ) disclosure( npc, 'Combat details', true );
   if ( extra.children.length ) {
    const label = extra.querySelector( '.cp-map' ) ? ( npc ? 'Map' : 'Map and combat details' ) : 'Combat details';
    disclosure( extra, label, false );
   }
   this.querySelectorAll( 'table.cp-rates' ).forEach( loot );
  } );
 } );
}() );
