# -*- coding: utf-8 -*-
"""A remoção de Marcas, Grupos, Funil e Área de Membros, afirmada pela ausência.

O design e o plano dessa remoção ficaram no repositório de onde este kit foi extraído e não vêm no
pacote. O contrato está aqui mesmo: a lista MODULOS abaixo é o que não pode voltar a existir.

Remoção também é TDD, com o sinal trocado: cada teste aqui foi escrito e visto FALHANDO enquanto a
feature ainda existia. O que eles guardam é que ela não volta de carona, num import esquecido dentro
de uma função ou num botão sobrando no HTML.
"""
import importlib, io, json, os, re, sys, unittest

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)

MODULOS = ("marcas", "grupos", "whatsapp", "disparos", "motor_marca", "motor_marca_estado",
           "grade", "instagram", "reels", "link_bio", "reposicao", "funil", "membros", "memberfy_api")


def fonte(*partes):
    with io.open(os.path.join(RAIZ, *partes), encoding="utf-8") as f: return f.read()


def fonte_se_existe(*partes):
    u"""O texto do arquivo, ou None se ele não existe neste repositório.

    Existe porque este módulo guarda uma remoção antiga ancorada em documentos internos da operação
    de origem (o PENDENCIAS.md, o runbook). No kit distribuível esses documentos saem de propósito,
    e aí a guarda é satisfeita por construção: o item removido não pode estar num arquivo que não
    existe. O teste PULA dizendo isso, em vez de estourar FileNotFoundError (que esconderia o
    motivo) ou de ser apagado (que perderia a guarda em quem tem o arquivo)."""
    p = os.path.join(RAIZ, *partes)
    if not os.path.exists(p): return None
    with io.open(p, encoding="utf-8") as f: return f.read()


class TestTelasERotas(unittest.TestCase):
    def test_o_menu_nao_tem_mais_grupos_nem_marcas(self):
        from painel import ui
        html = ui.pagina(u"x", u"", "inbox", {})
        self.assertNotIn(u'href="/grupos"', html)
        self.assertNotIn(u'href="/marcas"', html)

    def test_as_telas_nao_existem_mais(self):
        for mod in ("painel.tela_funil", "painel.tela_grupos", "painel.tela_marcas", "painel.tela_motor"):
            with self.subTest(mod=mod):
                self.assertRaises(ImportError, importlib.import_module, mod)

    def test_o_servidor_nao_tem_mais_os_tratadores_de_rota(self):
        """Os tratadores saem aqui; a string "/funil/" ainda aparece no destino das acoes wa_/mb_/ig_,
        que e da tarefa seguinte e tem teste proprio la."""
        s = fonte("painel", "servidor.py")
        for rota in (u'p.startswith("/funil/")', u'p == "/grupos"', u'p == "/marcas"',
                     u'p.startswith("/motor/")'):
            self.assertNotIn(rota, s, rota)

    def test_a_pagina_da_construcao_nao_linka_o_funil(self):
        self.assertNotIn(u'href="/funil/', fonte("painel", "telas.py"))


class TestAcoes(unittest.TestCase):
    PREFIXOS = ("wa_cadastrar", "wa_compor", "mc_salvar", "mt_peso", "ig_publicar", "mb_publicar")

    def test_as_acoes_devolvem_recusa_e_nao_excecao(self):
        from painel import servidor
        for ac in self.PREFIXOS:
            with self.subTest(ac=ac):
                erro = servidor.acao({"acao": [ac], "id": ["constr-x"]})
                self.assertTrue(erro, ac)
                self.assertIsInstance(erro, str)

    def test_o_servidor_nao_tem_mais_os_blocos(self):
        s = fonte("painel", "servidor.py")
        for t in (u'ac == "wa_compor"', u'ac.startswith("wa_")', u'ac.startswith("mb_")',
                  u'ac.startswith("mt_")', u'ac.startswith("mc_")', u'ac.startswith("ig_")',
                  u'"/funil/"'):
            self.assertNotIn(t, s, t)

    def test_nenhum_html_posta_essas_acoes(self):
        for nome in ("telas.py", "tela_pagina.py", "tela_criativos.py", "ui.py", "tela_estilos.py"):
            s = fonte("painel", nome)
            for p in ("wa_", "mc_", "mt_", "ig_", "mb_"):
                self.assertNotIn(u'value="%s' % p, s, "%s em %s" % (p, nome))


class TestModulos(unittest.TestCase):
    def test_nenhum_modulo_do_subsistema_importa(self):
        for m in MODULOS:
            with self.subTest(mod=m):
                self.assertRaises(ImportError, importlib.import_module, "construcao." + m)

    def test_nenhum_arquivo_que_fica_importa_os_removidos(self):
        """Review Focus: import de carona num modulo ou num teste que fica."""
        # o nome pode estar em QUALQUER posicao de um `from x import a, b, c`, nao so na primeira
        padrao = re.compile(r"(?m)^\s*(?:from +\S+ +)?import +[^#\n]*\b(%s)\b" % "|".join(MODULOS))
        achados = []
        for raiz, ds, fs in os.walk(RAIZ):
            ds[:] = [d for d in ds if d not in (".git", "__pycache__")]
            for f in fs:
                if not f.endswith(".py"): continue
                p = os.path.join(raiz, f)
                with io.open(p, encoding="utf-8") as fh: m = padrao.search(fh.read())
                if m: achados.append("%s importa %s" % (os.path.relpath(p, RAIZ), m.group(1)))
        self.assertEqual(achados, [])


FLUXOS = ("funil-instagram", "funil-marca", "funil-membros", "funil-membros-publicar", "funil-whatsapp")


class TestMotorEFluxos(unittest.TestCase):
    def test_o_motor_nao_tem_mais_os_tres(self):
        for m in ("motor.batedor", "motor.batedor_acoes", "motor.disparar"):
            with self.subTest(mod=m):
                self.assertRaises(ImportError, importlib.import_module, m)

    def test_os_cinco_fluxos_sairam(self):
        for f in FLUXOS:
            self.assertFalse(os.path.exists(os.path.join(RAIZ, "fluxos", f + ".json")), f)

    def test_nenhum_alias_aponta_para_fluxo_apagado(self):
        """Review Focus: ALIAS_FLUXO mapeia nome velho para arquivo, e o arquivo pode ter sumido."""
        from motor import config
        for velho, novo in (getattr(config, "ALIAS_FLUXO", None) or {}).items():
            self.assertTrue(os.path.exists(os.path.join(config.FLUXOS_DIR, novo + ".json")),
                            "%s -> %s" % (velho, novo))

    def test_nenhum_fluxo_que_fica_chama_os_apagados(self):
        for f in sorted(os.listdir(os.path.join(RAIZ, "fluxos"))):
            if not f.endswith(".json"): continue
            s = fonte("fluxos", f)
            for morto in FLUXOS:
                self.assertNotIn(u'"%s"' % morto, s, "%s cita %s" % (f, morto))

    def test_as_unidades_systemd_sairam_das_DUAS_pastas(self):
        """A versao anterior deste teste olhava so systemd/, e passava verde por isso: o COMO-SUBIR
        diz que systemd/ e a pasta ANTIGA e que as unidades boas moram em docs/systemd/. Eram as boas
        que estavam sobrevivendo, prontas para a proxima maquina reabilitar o timer de minuto a minuto
        apontando para um disparar.py que nao existe mais."""
        for pasta in ("systemd", os.path.join("docs", "systemd")):
            for u in ("funil.service", "funil.timer"):
                self.assertFalse(os.path.exists(os.path.join(RAIZ, pasta, u)), "%s/%s" % (pasta, u))


class TestDocumentos(unittest.TestCase):
    def test_a_config_nao_tem_mais_nem_memberfy_nem_batedor(self):
        """O nome antigo prometia mais do que o corpo afirmava: faltavam as tres constantes
        MEMBERFY_* e toda a maquinaria do freio do batedor, que ficou sem nenhum consumidor."""
        s = fonte("motor", "config.py")
        for t in ("MEMBERFY", "SHARP_MODULE_PATH", "BATEDOR", "batedor"):
            self.assertNotIn(t, s, t)

    def test_o_fluxo_dos_bumps_nao_cita_mais_a_area_de_membros(self):
        s = fonte("fluxos", "produzir-bumps.json")
        self.assertNotIn(u"área de membros", s)
        json.loads(s)

    def test_as_pendencias_nao_tem_mais_o_item_velho_da_area_de_membros(self):
        """Pendencia de feature removida e ruido. Caminho de volta nao e: o arquivo serve justamente
        para o que espera decisao, e religar a area de membros e uma decisao em aberto."""
        s = fonte_se_existe("docs", "PENDENCIAS.md")
        if s is None:
            return self.skipTest(u"docs/PENDENCIAS.md é histórico interno e fica fora do kit")
        self.assertNotIn(u"14 áreas montadas e nenhuma publicada", s)
        self.assertNotIn(u"não cabe no storage da MemberFy", s)
        self.assertIn(u"caminho de volta", s)
        self.assertIn(u"6f3803f", s)   # o commit de onde o checkout sai

    def test_o_env_de_exemplo_nao_promete_o_que_nao_existe(self):
        """Review Focus: o exemplo esta no repositorio e passaria a mentir. O agentes.env de verdade
        nao e tocado, e nem lido alem dos nomes."""
        p = os.path.join(RAIZ, "agentes.env.exemplo")
        if not os.path.exists(p): return self.skipTest("sem arquivo de exemplo")
        nomes = re.findall(r"(?m)^([A-Z_]+)=", fonte("agentes.env.exemplo"))
        for n in ("MEMBERFY_API_KEY", "MEMBERFY_SUPABASE_URL", "MEMBERFY_ANCORA",
                  "MEMBERFY_SKILL", "SHARP_MODULE_PATH"):
            self.assertNotIn(n, nomes, n)


class TestInstalacao(unittest.TestCase):
    """O que o runbook e o instalador mandam fazer na PROXIMA maquina. A remocao nao vale de nada se
    a instalacao seguinte reerguer o que saiu."""

    def test_o_instalador_nao_habilita_mais_o_funil(self):
        """instalar.sh roda com `set -e` e dava enable numa unidade que nao existe mais: o script
        abortava ali, antes das instrucoes finais, e provisionar maquina nova quebrava."""
        self.assertNotIn(u"funil", fonte("instalar.sh"))

    def test_o_runbook_nao_fala_mais_do_subsistema(self):
        # No kit o runbook chama INSTALAR.md; na operação de origem, COMO-SUBIR.md. Vale o que existir.
        s = fonte_se_existe("INSTALAR.md") or fonte_se_existe("COMO-SUBIR.md")
        if s is None:
            return self.skipTest(u"sem runbook neste repositório")
        for t in (u"funil.timer", u"funil.service", u"área de membros", u"memberfy", u"MEMBERFY",
                  u"BATEDOR_ATIVO", u"batedor", u"link-bio", u"sharp", u"pikepdf"):
            self.assertNotIn(t, s, t)

    def test_o_env_de_exemplo_nao_tem_batedor(self):
        self.assertNotIn(u"BATEDOR_ATIVO", fonte("agentes.env.exemplo"))

    def test_o_adaptador_do_whatsapp_e_o_cofre_dele_sairam(self):
        """106 linhas e 11 testes que nao tinham mais nenhum chamador depois que o disparar.py saiu."""
        for m in ("motor.zapi", "motor.segredos"):
            with self.subTest(mod=m):
                self.assertRaises(ImportError, importlib.import_module, m)


if __name__ == "__main__":
    unittest.main()
