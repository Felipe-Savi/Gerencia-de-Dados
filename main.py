import enum
from enum import Enum

import traceback
import logging

from dataclasses import dataclass

import requests
from bs4 import BeautifulSoup
from time import sleep
import json

import re

#from requests_html import HTMLSession

last_status_code = 404

class Log_Mode(Enum):
    DEBUG   = enum.auto()
    WARNING = enum.auto()
    INFO    = enum.auto()

def log(mode, text, *args):
    match mode:
        case Log_Mode.DEBUG:
            print('DEBUG: ', end='')

        case Log_Mode.WARNING:
            print('WARNING: ', end='')

        case Log_Mode.INFO:
            print('INFO: ', end='')

    print(text, *args)

def log_warning(text, *args):
    log(Log_Mode.WARNING, text, *args)

def log_debug(text, *args):
    log(Log_Mode.DEBUG, text, *args)



class Site_Server(Enum):
    MAGAZINE_LUIZA = enum.auto()
    KABUM          = enum.auto()

@dataclass
class Context:
    search      : str = ''
    site_server : Site_Server = Site_Server.MAGAZINE_LUIZA

    search_link : str = ''
    path_link   : str = ''
    root_link   : str = ''

    main_page_html : str = ''
    main_page_soup : BeautifulSoup = BeautifulSoup()

    product_html : str = ''
    product_soup : BeautifulSoup = BeautifulSoup()



def load_site_fast(link, path_link):
    import random

    user_agents = [
        'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
        'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/14.0.3 Safari/605.1.15',
        'Mozilla/5.0 (Linux; Android 10; Pixel 3 XL) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.114 Mobile Safari/537.36'
    ]

    headers = {
        'User-Agent': user_agents[0], #random.choice(user_agents),
        'Accept-Language': 'en-US,en;q=0.9',
        'Accept-Encoding': 'gzip, deflate, br',
        'Connection': 'keep-alive',
        'Referer': path_link
    }

    response = requests.get(link, headers=headers)

    global last_status_code
    status_code = response.status_code

    last_status_code = status_code

    if status_code != 200:
        print('NOTE: Status code: {}'.format(response.status_code))
        return None

    #if status_code != 200:
    #    print('Status code: {}'.format(response.status_code))

    html = response.text
    assert(html is not None)

    return html

def load_site_slow(link, path_link):
    session = HTMLSession()
    response = session.get(link)

    status_code = response.status_code
    if status_code != 200:
        print('Status code: {}'.format(response.status_code))

    response.html.render()  # This executes JavaScript, unlike "requests.get"
    html = response.html.html

    assert(html is not None)

    return html

def load_site(link, path_link):
    return load_site_fast(link, path_link)

def load_site_until_success(context, link):
    while True:
        try:
            html = load_site(link, context.product_root_link)
            break
        except:
            pass

    return html
            
def init_product_info():
    product_info = {
        'preco'            : 0.0,
        'avaliacao'        : 0.0,
        'qtd_avaliacoes'   : 0,

        'modelo'           : '',
        'marca'            : '',
        'resolucao'        : '',
        'tamanho_tela'     : '',
        'taxa_atualizacao' : '',
        'dimensoes'        : '',
        'peso'             : '',

        'link'             : '',
    }

    return product_info

def product_info_filter(product_info, site_server):
    old_product_info = product_info
    product_info = None

    new_product_info = init_product_info()

    match_int   = r'\d+'
    match_float = r'(?:[0-9]*[,.])?[0-9]+'
    match_non_digits = r'[a-zA-Z\s:]*'

    def pure_br_float_str_to_float(f):
        s = f.replace('.', '').replace(',', '.')
        return float(s)

    def br_float_str_to_float(f):
        s = f.replace(',', '.')
        return float(s)

    if type(old_product_info['preco']) == str:
        match = re.search(f'({match_float})', old_product_info['preco'], re.IGNORECASE)
        new_product_info['preco'] = pure_br_float_str_to_float(match.group(1))
    else:
        new_product_info['preco'] = old_product_info['preco']

    new_product_info['avaliacao']        = old_product_info['avaliacao']
    new_product_info['qtd_avaliacoes']   = old_product_info['qtd_avaliacoes']

    new_product_info['link']             = old_product_info['link']

    def filter1():
        new_product_info['modelo']           = old_product_info['modelo'].strip()
        new_product_info['marca']            = old_product_info['marca'].strip()

        matches = {
            'resolucao'        : [f'({match_int}) ?x ?({match_int})',                         2, int],
            'tamanho_tela'     : [f'({match_float})',                                         1, br_float_str_to_float],
            'taxa_atualizacao' : [f'({match_int})',                                           1, int],
            'dimensoes'        : [f'({match_float}){match_non_digits}({match_float}){match_non_digits}({match_float})', 3, br_float_str_to_float],
            #'dimensoes'        : [f'({match_float}) ?x ?({match_float}) ?x ?({match_float})', 3, br_float_str_to_float],
            'peso'             : [f'({match_float})',                                         1, br_float_str_to_float],
        }

        for key in matches:
            pattern, count, cast = matches[key]

            info = old_product_info[key] if type(old_product_info[key]) == str else ''

            #if key == 'dimensoes':
            #    breakpoint()

            match = re.search(pattern, info, re.IGNORECASE)
            if match is None:
                pass
                #breakpoint()
            else:
                if count == 1:
                    new_product_info[key] = cast(match.group(1))
                else:
                    lst = []
                    for i in range(1, count+1):
                        lst.append(cast(match.group(i)))
                    new_product_info[key] = lst

    def filter2():
        if site_server == Site_Server.MAGAZINE_LUIZA:
            try:
                weight_in_grams = new_product_info['peso'] * 1000
                new_product_info['peso'] = weight_in_grams
            except:
                pass

        if re.search('cm', old_product_info['dimensoes'], re.IGNORECASE):
            for i in range(len(new_product_info['dimensoes'])):
                new_product_info['dimensoes'][i] *= 10

    def filter3():
        defaults = {
            'preco'            : 0.0,
            'avaliacao'        : 0.0,
            'qtd_avaliacoes'   : 0,

            'modelo'           : '',
            'marca'            : '',
            'resolucao'        : [0, 0],
            'tamanho_tela'     : 0.0,
            'taxa_atualizacao' : 0,
            'dimensoes'        : [0.0, 0.0, 0.0],
            'peso'             : 0.0,

            'link'             : '',
        }

        for key in new_product_info:
            if type(new_product_info[key]) != type(defaults[key]):
                new_product_info[key] = defaults[key]

    filter1()
    filter2()
    filter3()

    return new_product_info

product_info_matches = {
    'modelo'           : [r'.*modelo.*'],
    'marca'            : [r'.*marca.*'],
    'resolucao'        : [r'.*resolução.*'],
    'tamanho_tela'     : [r'.*tamanho.*tela.*', r'tamanho:'],
    'taxa_atualizacao' : [r'.*taxa.*'],
    'dimensoes'        : [r'.*dimensões(?!.*\bembalagem\b).*'],
    'peso'             : [r'.*peso(?!.*\bembalagem\b).*'],
}



def magazine_search(soup, tag, attribute):
    return soup.find(tag, attrs={'data-testid': attribute})

def magazine_find_products(soup):
    listing_div = magazine_search(soup, 'div', 'product-list')
    c = listing_div
    c = c.find_all()[0]

    products = c

    return products

def magazine_get_product_link(context, product):
    product_link = product.find_all()[0]
    path = context.product_root_link + product_link.get('href')
    return path

def magazine_filter_product(title):
    #matches = [r'^bicicleta', r'^computador', r'^kit']

    #for match in matches:
    #    if re.match(match, title, re.IGNORECASE):
    #        return False
    #
    #return True

    pattern = r'^monitor'

    return bool(re.match(pattern, title, re.IGNORECASE))


def magazine_get_product_info(context, link):
    initial_wait_time = 1
    wait_time = initial_wait_time

    trying_to_load = True

    while trying_to_load:
        product_html = load_site_until_success(context, link)

        if last_status_code == 429:
            print('Too many requests. Waiting {} seconds...'.format(wait_time))
            sleep(wait_time)
            wait_time *= 2
        else:
            try:
                product_soup = BeautifulSoup(product_html, 'html.parser')
                #print(product_soup)

                context.product_link = link
                context.product_html = product_html
                context.product_soup = product_soup

                product_info = init_product_info()

                product_info['link'] = context.product_link

                #print(product_soup)

                title = magazine_search(context.product_soup, 'h1', 'heading').text

                trying_to_load = False

            except:
                print('Caught in the anti-bot system')
                print('Enter in {} and fill the captcha'.format(link))
                print('Press enter when done')
                input()

            #try:
            #    product_soup = BeautifulSoup(product_html, 'html.parser')
            #    #print(product_soup)

            #    context.product_link = link
            #    context.product_html = product_html
            #    context.product_soup = product_soup

            #    product_info = init_product_info()

            #    product_info['link'] = context.product_link

            #    title = magazine_search(context.product_soup, 'h1', 'heading').text
            #except:
            #    print('Caught in the anti-bot system')
            #    print('Enter in {} and fill the captcha'.format(link))
            #    print('Press enter when done')
            #    input()

    #breakpoint()
    if not magazine_filter_product(title):
        return None

    try:
        price = magazine_search(context.product_soup, 'p', 'price-value').text
    except:
        return None
    rating_and_count_raw = magazine_search(context.product_soup, 'span', 'rating-label').text

    rating_and_count = re.findall(r"[\d.]+|\d+", rating_and_count_raw)

    #print('Link: {}'.format(context.product_link))

    product_info['preco'] = price

    try:
        product_info['avaliacao'] = float(rating_and_count[0])
        product_info['qtd_avaliacoes'] = int(rating_and_count[1])
    except IndexError:
        product_info['avaliacao'] = 0.0
        product_info['qtd_avaliacoes'] = 0

    def magazine_process_table():
        spec_sheet = magazine_search(context.product_soup, 'table', 'table-factsheet').find('tbody')

        lines = spec_sheet.find_all('tr')

        tela_field = None

        for line in lines:
            info, value = [x.text for x in line.find_all('td')]

            if re.match('tela', info, re.IGNORECASE):
                tela_field = value

            for key, matches in product_info_matches.items():
                for match in matches:
                    did_match = (
                        re.search(match, info, re.IGNORECASE)
                        #or re.search(match, value, re.IGNORECASE)
                    )
                    if did_match:
                        if product_info[key]:
                            log_warning('product_info[{}] was {} and now found also {}'.format(key, product_info[key], value))
                        # TODO: Maybe the first find is better.
                        product_info[key] = value

        return tela_field

    def magazine_process_table_field_tela(tela_field):
        if tela_field is None:
            return

        values = tela_field.split('|')

        for value in values:
            for key, matches in product_info_matches.items():
                for match in matches:
                    if re.search(match, value, re.IGNORECASE):
                        if product_info[key]:
                            log_warning('product_info[{}] was {} and now found also {}'.format(key, product_info[key], value))
                        # TODO: Maybe the first find is better.
                        product_info[key] = value

    def magazine_process_description():
        description = magazine_search(context.product_soup, 'div', 'product-detail-description').text
        #log_debug('Description: ', description)

        for key, matches in product_info_matches.items():
            for match in matches:
                matched_lines = re.findall(match, description, re.IGNORECASE)
                for line in matched_lines:
                    if product_info[key]:
                        pass
                        #log_warning('Description: product_info[{}] was {} and now found also {}'.format(key, product_info[key], line))
                    else:
                        product_info[key] = line

    try:
        tela_field = magazine_process_table()
        magazine_process_table_field_tela(tela_field)
    except AttributeError:
        pass

    magazine_process_description()

    #print()
    #print('Link: {}'.format(context.product_link))
    #for key, value in product_info.items():
    #    print('{}: {}'.format(key, value))

    return product_info



def kabum_find_products(context: Context):
    products = [int(x) for x in re.findall(r'code\\":(\d+)', context.main_page_html)]
    return products

def kabum_get_product_link(context, product):
    link = context.product_root_link + '/{}'.format(product)
    return link

def kabum_get_product_info(context, link):
    product_html = load_site_until_success(context, link)

    context.product_link = link
    context.product_html = product_html
    context.product_soup = BeautifulSoup(product_html, 'html.parser')

    title = None

    def parse_json():
        script_begin = r'<script.*?>'
        #script_begin = r'<script type="application/ld+json">'
        script_end   = r'</script>'

        pattern = script_begin + r'(.*?)' + script_end

        return re.findall(pattern, context.product_html, re.DOTALL)[0]

    json_str = parse_json()
    #print('json_str:', json_str)

    all_info = json.loads(json_str)

    #def get_json_attribute(attribute_name):
    #    in_quotes = r'(?:[^"\\]|\\.)*'
    #    pattern = '"{}": "({})"'.format(attribute_name, in_quotes)
    #    return re.findall(pattern, context.product_html)

    #print(context.product_html)

    #title = get_json_attribute('name')[0]
    #price = get_json_attribute('price')[0]
    #rating = get_json_attribute('ratingValue')[0]
    #price_currency = get_json_attribute('priceCurrency')[0]
    #review_count = get_json_attribute('reviewCount')[0]

    title = all_info['name']
    price = all_info['offers']['price']

    try:
        rating = all_info['aggregateRating']['ratingValue']
        review_count = all_info['aggregateRating']['reviewCount']
    except KeyError:
        rating = 0.0
        review_count = 0

    price_currency = all_info['offers']['priceCurrency']

    parsed_html = context.product_html

    def parse_technical_info_json():
        pattern = r'"technicalInformation":(.*)'

        return re.findall(pattern, context.product_html, re.DOTALL)[0]

    technical_info_str = parse_technical_info_json()

    technical_info_str = technical_info_str.replace('\\u0026nbsp;',   ' ')
    technical_info_str = technical_info_str.replace('\\u0026ccedil;', 'ç')
    technical_info_str = technical_info_str.replace('\\u0026otilde;', 'õ')
    technical_info_str = technical_info_str.replace('\\u0026atilde;', 'ã')
    technical_info_str = technical_info_str.replace('\\u0026aacute;', 'á')
    technical_info_str = technical_info_str.replace('\\u0026eacute;', 'é')
    technical_info_str = technical_info_str.replace('\\u0026iacute;', 'í')
    technical_info_str = technical_info_str.replace('\\u0026oacute;', 'ó')
    technical_info_str = technical_info_str.replace('\\u0026rdquo;',  '”')
    technical_info_str = technical_info_str.replace('\\u003c',        '<')
    technical_info_str = technical_info_str.replace('\\u003e',        '>')

    #print("###############################")
    #print(technical_info_str)

    technical_info = None

    def save_object_parsed(obj):
        nonlocal technical_info
        technical_info = obj

    try:
        technical_info = json.loads(technical_info_str, object_hook=save_object_parsed)
    except json.decoder.JSONDecodeError:
        pass

    infos = [
        'modelo'          ,
        'marca'           ,
        'resolucao'       ,
        'tamanho_tela'    ,
        'taxa_atualizacao',
        'dimensoes'       ,
        'peso'            ,
    ]

    #print(technical_info)

    product_info = init_product_info()

    product_info['link'] = context.product_link

    def parse_info(technical_info, name):
        if technical_info is None:
            return None

        if name == 'peso':
            return technical_info['weight']

        out = None

        if name == 'modelo':
            matches = [r'modelo: ?(.*?)<']
        elif name == 'marca':
            matches = [r'marca: ?(.*?)<']
        elif name == 'resolucao':
            matches = [
                r'resolução máxima: ?(.*?)<',
                r'resolução: ?(.*?)<',
                r'resolução[^:]*: ?(.*?)<',
            ]
        elif name == 'tamanho_tela':
            matches = [
                r'tamanho \(polegadas\): ?(.*?)<',
                r'tamanho \[polegadas\]: ?(.*?)<',
                r'tamanho: ?(.*?)<',
                r'tela: ?(.*?)<',
                r'Tamanho do Painel \(polegadas\): ?(.*?)<'
            ]
        elif name == 'taxa_atualizacao':
            matches = [
                r'(\d+ ?hz)',
                #r'Taxa de atualização[^:]*: ?(.*?)<',
                #r'Frequência Nativa do Painel: ?(.*?)<',
            ]
        elif name == 'dimensoes':
            matches = [
                r'Dimensões(?:.*?)sem[^:]*: ?(.*?)</p>',
                #r'Dimensões monitor sem base: </span>\(L x A x P\) (.*?)<',
                r'Dimensões[^:]*: ?(.*?)<',
                r'Dimensões Físicas \(L x A x P\): (.*?)<'
            ]

        for match in matches:
            out = re.search(match, technical_info['text'], re.IGNORECASE)

            if out is not None and len(out.group(1)) > 0:
                return out.group(1)

        return None


    for key in infos:
        value = parse_info(technical_info, key)
        if value is not None:
            product_info[key] = value


    #print(context.product_soup)
    #exit(0)
    #technical_info = context.product_soup.find('div', attrs={'id': 'technicalInformation'})
    #print(technical_info)

    #print()
    #print('Title: {}'.format(title))
    #print('Price: {} {}'.format(price, price_currency))
    #print('Rating: {} ({} reviews)'.format(rating, review_count))

    assert(price_currency == 'BRL')

    product_info['preco'] = float(price)
    product_info['avaliacao'] = float(rating)
    product_info['qtd_avaliacoes'] = int(review_count)

    return product_info



def parse_products_from_site_server(site_server, max_products):
    parsed_products = []

    context = Context()

    context.search = 'monitor'

    context.site_server = site_server

    match context.site_server:
        case Site_Server.MAGAZINE_LUIZA:
            context.search_link = 'https://www.magazineluiza.com.br/busca/{}/'.format(context.search)
            context.product_root_link = 'https://www.magazineluiza.com.br'
            context.root_link = 'https://www.magazineluiza.com.br'
            context.page_link = 'https://www.magazineluiza.com.br/busca/' + context.search + '/?page={}'

            #context.search_link = search_link
            #context.product_root_link = product_root_link
            #context.root_link = root_link

        case Site_Server.KABUM:
            context.search_link = 'https://www.kabum.com.br/busca/{}'.format(context.search)
            context.product_root_link = 'https://www.kabum.com.br/produto'
            context.root_link = 'https://www.kabum.com.br'

            if context.search == 'monitor':
                context.page_link = 'https://www.kabum.com.br/computadores/monitores?page_number={}&page_size=100&facet_filters=&sort=most_searched'
            else:
                context.page_link = 'https://www.kabum.com.br/busca/{}?page_number={}&page_size=100&facet_filters=&sort=most_searched' \
                    .format(context.search, '{}')

            #context.search_link = search_link
            #context.product_root_link = product_root_link
            #context.root_link = root_link

    print('\n\n')
    print('Link: {}'.format(context.search_link))

    #headers = {
    #    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
    #}


    page_i = 0
    total_products = 0

    while True:
        page_i += 1

        print('\n\n########## PAGINA {} ############\n\n'.format(page_i))

        while True:
            if context.site_server == Site_Server.MAGAZINE_LUIZA:
                link = context.page_link.format(page_i)
                context.main_page_html = load_site(link, link)
                if context.main_page_html is None:
                    continue
                context.main_page_soup = BeautifulSoup(context.main_page_html, 'html.parser')

                #page = str(context.main_page_soup)
                #print(page)
            else:
                link = context.page_link.format(page_i)
                context.main_page_html = load_site(link, link)
                if context.main_page_html is None:
                    continue
                context.main_page_soup = BeautifulSoup(context.main_page_html, 'html.parser')

                #print('Link2:', link)
                #print(context.main_page_html)

            break

        if context.site_server == Site_Server.MAGAZINE_LUIZA:
            products = magazine_find_products(context.main_page_soup)
        else:
            products = kabum_find_products(context)

        print('Total products: {}'.format(len(products)))

        for i, product in enumerate(products):
            context.product = product

            if context.site_server == Site_Server.MAGAZINE_LUIZA:
                link = magazine_get_product_link(context, product)
                product_info = magazine_get_product_info(context, link)
            else:
                link = kabum_get_product_link(context, product)
                product_info = kabum_get_product_info(context, link)

            if product_info is not None:
                product_info = product_info_filter(product_info, context.site_server)

                parsed_products.append(product_info)
                total_products += 1
                print(product_info)

            if total_products >= max_products:
                break

        if total_products >= max_products:
            break

        #if context.site_server == Site_Server.KABUM:
        #    print("NOTE: KABUM ONLY WORKS FOR FIRST PAGE")
        #    break

    return parsed_products



def main2():
    parsed_products = []

    parsed_products.extend(parse_products_from_site_server(Site_Server.MAGAZINE_LUIZA, 100))
    #print(parsed_products)



def main():
    total_products_from_each_site = 500

    def menu():
        run_menu = True

        while run_menu:
            while True:
                print()
                print('Options:')
                print('1. Query monitors')
                print('2. Update monitor info')
                print('3. Quit')

                print('Enter the number of the option: ', end='', flush=True)

                try:
                    option = int(input())
                    break
                except ValueError:
                    print('Invalid option!!!\n')
                    continue

                assert False, "Unreachable code"

            print()

            if option == 1:
                print('What do you want to query? There are the following attributes:')

                types = {
                    'preco'            : 'float',
                    'avaliacao'        : 'float',
                    'qtd_avaliacoes'   : 'int',

                    'modelo'           : 'str',
                    'marca'            : 'str',
                    'resolucao'        : '[int, int]',
                    'tamanho_tela'     : 'float',
                    'taxa_atualizacao' : 'int',
                    'dimensoes'        : '[float, float, float]',
                    'peso'             : 'float',

                    'link'             : 'str',
                }

                product_info_template = init_product_info()
                for key in product_info_template:
                    print('* {:<16} : {}'.format(key, types[key]))

                print('Enter your query as a python expression.')
                print('Some examples are:')
                print('    product[\'modelo\'] == \'24GS60F-B\'')
                print('    product[\'marca\'] == \'LG\'')
                print('    product[\'resolucao\'][0] == 1920')
                print('')
                print('Enter you expression:', flush=True)

                expression = input()

                with open('output.json') as input_file:
                    product_infos = json.load(input_file)

                for product in product_infos:
                    if eval(expression):
                        print(product)

            elif option == 2:
                print('Are you sure you want to update (this may take some time)? (y/n) ', end='', flush=True)
                answer = input().strip().lower()

                if answer == 'y':
                    print('\nUPDATING...')

                    parsed_products = []

                    parsed_products.extend(parse_products_from_site_server(Site_Server.MAGAZINE_LUIZA, total_products_from_each_site))
                    parsed_products.extend(parse_products_from_site_server(Site_Server.KABUM, total_products_from_each_site))

                    with open('output.json', 'w') as out_file:
                        json.dump(parsed_products, out_file, indent=4)

                    print("\nFINISHED UPDATING")
                else:
                    print('UPDATING CANCELLED')

            elif option == 3:
                print('QUITTING...')
                run_menu = False

    menu()



main()
