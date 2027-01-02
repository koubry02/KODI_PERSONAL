# RunScript(plugin.video.jacktook/eptest.py,<episode>,<outro start s>,<outro end s>,<slow search s>)
import sys, xbmc, time
EP, OS, OE, SLOW = (int(x) for x in ARGS)
def data(ep):
    f = '/t/Second.Film.2018.mkv' if ep % 2 else '/t/Third.Film.2019.mkv'
    return {'title': 'Low Tide', 'url': f, 'mode': 'tv', 'type': 'Direct', 'ids': {'tmdb_id': '9000', 'imdb_id': 'tt9000000', 'tvdb_id': '1'},
            'tv_data': {'name': 'Part %d' % ep, 'season': 1, 'episode': ep}, 'is_torrent': False, 'direct_playback_handoff': True}
try:
    import lib.player as P
    J = P.JacktookPLayer
    P.kodilog = lambda m, *a, **k: xbmc.log('JT ' + str(m), xbmc.LOGINFO)
    for n in ('_kp_wait_shown','select_audio_stream','handle_subtitle_selection','handle_playback_start','update_playback_progress','check_autoscrape_threshold','playback_close_dialogs','check_next_dialog','check_skip_intro','_consume_next_dialog_action','_handle_next_dialog_action'):  # WRAP
        def w(n=n, f=getattr(J, n)):
            def g(self, *a, **k):
                if n not in seen: seen.add(n); xbmc.log('JT> ' + n, xbmc.LOGINFO)
                return f(self, *a, **k)
            return g
        seen = set(); setattr(J, n, w())
    def seg(self):
        self.skip_intro_segments = {'outro': {'start_ms': OS * 1000, 'end_ms': OE * 1000}} if OS else {}
    J.fetch_introdb_segments = seg
    def nxt(self):
        ep = int(self.data['tv_data']['episode'])
        return {'name': 'Part %d' % (ep + 1), 'season': 1, 'episode': ep + 1} if ep < 3 else None
    J._get_next_episode_data = nxt
    def cached(self, tv, ids):
        if not getattr(J, '_t_found', 0) == tv['episode']: return False
        J._nextep_queue.append({'data': dict(data(tv['episode']), autoplay=True, playnext_context=True)})
        self._kp_next_cover() if self.isPlayingVideo() else None
        self.stop(); P.clear_property('jacktook_next_dialog_action'); return True
    J._queue_from_autoscrape_cache = cached
    J._t_found = 0
    import lib.utils.player.utils as U
    def scrape(item, tv, force=False):
        xbmc.sleep((3 if SLOW >= 60 else SLOW) * 1000); J._t_found = tv['episode'] if SLOW < 60 else 0
    U.autoscrape_next_episode = scrape
    d = data(EP)
    if EP == 0:  # FILM
        d.update(mode='movies', title='Second Film', url='/t/Second.Film.2018.mkv'); d.pop('tv_data'); d['ids']=dict(d['ids'],tmdb_id='9010')
        def stinger(self):
            seg(self); self.has_stinger = True; self.stinger_keywords = ['aftercreditsstinger']
        J.fetch_stinger_info = stinger
    J().run(data=d)
except BaseException:
    import traceback; xbmc.log('JTTEST ' + traceback.format_exc(), xbmc.LOGERROR)
