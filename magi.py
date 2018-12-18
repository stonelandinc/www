#!/usr/bin/env python3

import html
import json
import os
import re
import sys

import click
import requests
import toml

import pandas as pd

from bs4 import BeautifulSoup as bs
from datetime import datetime as dt


STONEAPI = "https://i.stoneapi.org/f031e8dfe56dfc59ad76ad9877ff7ef7/"
FINISHES = ['suede', 'leather', 'honed', 'polished', 'brushed', 'standard', 'dual', 'gui']
INVENTORYMDFILES = os.path.join(os.path.dirname(os.path.abspath('__file__')), 'content', 'inventory')
COLOR_CONTENT = '''+++
title = "{0}"
+++
'''
DESCRIPTION = "{0} is a beautiful {1} {2} from {3}. It's an excellent choice for kitchen or bathroom countertops and flooring. Check out {0}'s pictures and come select a slab at one of our showrooms."

DESCRIPTION_QUARTZ = "{0} is a premium {1} quartz manufactured by Teltos. It's an excellent choice for kitchen or bathroom countertops and flooring. Check out {0}'s pictures or order a sample."




class MDInventoryFile(object):

    def __init__(self, rawname):
        if os.path.isdir("content/inventory"):
            inventory_files = os.path.abspath("content/inventory/")
        else:
            print ("inventory folder not found")
            sys.exit()
       
        self.name = rawname.replace("_", " ").lower()
        filename = rawname.replace(" ", "_").lower()        # the norm is to write stone names with underscores
        if not filename.endswith(".md"):
            filename = filename+".md"                       # adds '.md' to refer to markdown file
        
        

        if filename in os.listdir(inventory_files):
            self.filename = filename        
        else:
            with open(os.path.join(inventory_files, filename), "w+") as f:
                f.write(COLOR_CONTENT.format(self.name))
            self.filename = filename
        
        self.filepath = os.path.join(inventory_files, self.filename)
        
        # load frontmatter into a dictionary
        self.frontmatter = {}
        with open(self.filepath) as f:
            for line in f:
                if not line.startswith("++"):
                    self.frontmatter.update(toml.loads(line))
       
       
    # writes to file also
    def add_key(self, key, *value, write_to_file=True):
        if len(value) == 1:
            self.frontmatter[key] = value[0]
        else:
            self.frontmatter[key] = ""
        
        if write_to_file:
            with open(self.filepath,'w') as f:
                f.write("+++\n")
                f.write(toml.dumps(self.frontmatter))
                f.write("+++")

        return self.frontmatter


    def delete_key(self, key):
        self.frontmatter.pop(key, None)
        with open(self.filepath,'w') as f:
            f.write("+++\n")
            f.write(toml.dumps(self.frontmatter))
            f.write("+++")
        return self.frontmatter



class XLSInventory(object):

    def __init__(self, xlfile):
        with open(xlfile) as f:
            soup = bs(f.read(), 'lxml')
        tables = soup.find_all("table")
        self.df = pd.read_html(str(tables[2]), header=0)[0]

        self._clean_frame()
    
        
    
    def _clean_frame(self):
        pat1 = re.compile('\d.*|t*\d.*|tt\s+\d*|aka:.*|:.*')
        pat2 = re.compile('\(.*\)')
        rp = []

        self.df = self.df.dropna(axis=1, how='all')
        self.df = self.df.ix[self.df.Category.notna()]                                                          # drop rows in which Category is NaN
        self.df = self.df.loc[~(self.df['Type/Form'] == 'Tile')]                                                # drop rows in which Type/Form is Tile
        self.df = self.df.drop(['SKU', 'Kind', "Type/Form", 'Status', "Pref.Supplier", "Notes", "Unnamed: 9"], axis=1)   # drop columns we don't need
        self.df = self.df.replace(["Qtz"], ["Quartz"])                                                          
        
        self.df.rename(columns={"Item Name": "name", "Category":"stonetype"}, inplace=True) # change names
        
        newdf = pd.DataFrame(columns=('name', 'stonetype'))
        
        for row in self.df.itertuples():
            dict1 = {}
            if isinstance(row.stonetype, str):       
                stonetype = row.stonetype.lower()
                pname = row.name.lower()
                pname = re.sub(pat1, '', pname).strip()
                pname = re.sub(pat2, '', pname).strip()

            new_pname = []
            split_pname = re.split("-| ", pname)
            for pn in split_pname:
                if pn and not pn.startswith("-") and pn not in FINISHES:
                    new_pname.append(pn)
            
            dict1 = {'name':"_".join(new_pname), 'stonetype':stonetype}
            rp.append(dict1)


        self.df = pd.DataFrame.from_records(rp, columns={"stonetype","name"})

        self.df = self.df.drop_duplicates()

        return self.df
    
    def skugen(self):
        for i in self.df.name:
            i

####################
# Internal functions
####################
    
def _add_description(name):
    fn = MDInventoryFile(name)
    if "brands" in fn.frontmatter:
        description = DESCRIPTION_QUARTZ.format(fn.frontmatter['title'].title(), fn.frontmatter['color'])
    else:
        description = DESCRIPTION.format(fn.frontmatter['title'].title(), fn.frontmatter['color'], fn.frontmatter['stonetype'], fn.frontmatter['origin'].title())

    fn.add_key("description", description)
    
    return description


def _add_catalog_slug(name):
    catalog_slug = "{0}-{1}"
    fn = MDInventoryFile(name)
    one  = fn.frontmatter['title'].replace(" ", "-")
    two = fn.frontmatter['stonetype']
    catalog_slug = catalog_slug.format(one, two)
    fn.add_key("slug", catalog_slug)


# returns all inventory files in content/inventory
def _discover_mdfiles(without_file_extension=False):
    inventory_files = []
    if os.path.isdir(INVENTORYMDFILES):
        inventory_filepath = INVENTORYMDFILES
        for f in os.listdir(inventory_filepath):
            if f != "_index.md" and f.endswith(".md"):
                if without_file_extension:
                    inventory_files.append(f[:-3])
                else:
                    inventory_files.append(f)

    return inventory_files


def _discover_pictures():
    r = requests.get(STONEAPI)
    content = r.content.decode("ISO-8859-1")
    pictures = json.loads(content)['colors']
    return pictures


def _compare(allxls, pictures, mdfiles): 

    sall = set(allxls)
    spic = set(pictures)
    smdf = set(mdfiles)
    
    # 110 - need a webpage
    need_webpages = sall.difference(smdf).intersection(spic)

    # 101 - need pictures
    need_pictures = sall.difference(spic).intersection(smdf)

    # 010, 011, 001 - investigate why webpage/picture exists but not in all.xls
    investigate1 = spic.difference(sall).difference(smdf)       # 
    investigate2 = spic.intersection(smdf).difference(sall)
    investigate3 = smdf.difference(spic).difference(sall)

    need_investigation = investigate1.union(investigate2).union(investigate3)

    # 100 - investigate why there is no picture or webpage for a stone
    need_both = sall.difference(spic).difference(smdf)
    
    return {'need_webpages':need_webpages, 'need_pictures':need_pictures, 'need_investigation':need_investigation, 'need_both':need_both}



######################
# CLI Commands
######################

@click.group()
def cli():
    pass
    

@cli.command()
@click.argument('xls_file', default="All.xls", required=True)
@click.option('--output', '-o', default=None, type=click.File('w'), help="File to store output.")
def nb(xls_file, output):
    """Stones that Need Both (webpages & pictures) (stonelandinc.com | stoneapi.org)"""

    allxls = XLSInventory(xls_file)
    inv = allxls.df['name'].tolist()
    pictures = _discover_pictures()
    mdfiles = _discover_mdfiles(without_file_extension=True)
    
    res = _compare(inv, pictures, mdfiles)
    click.echo("# {0}".format(str(dt.now())), file=output)
    click.echo("# Need Both (Pictures & Webpages): {} colors".format(len(res['need_both']), file=output))
    click.echo("", file=output)
    for r in sorted(res['need_both']):
        click.echo(r, file=output)



@cli.command()
@click.argument('xls_file', default="All.xls", required=True)
@click.option('--output', '-o', default=None, type=click.File('w'), help="File to store output.")
@click.option('--generate', '-g', is_flag=True, default=False, help="Create MD file for stones.")
def nw(xls_file, output, generate):
    """Stones that Need Webpages (stonelandinc.com). I.E Pictures exist."""

    allxls = XLSInventory(xls_file)
    inv = allxls.df['name'].tolist()
    pictures = _discover_pictures()
    mdfiles = _discover_mdfiles(without_file_extension=True)
   
    res = _compare(inv, pictures, mdfiles)

        
    click.echo("# {0}".format(str(dt.now())), file=output)
    click.echo("# Need Webpages: {} colors".format(len(res['need_webpages']), file=output))
    if generate:
        click.echo("Added MD files for these colors", file=output)
    click.echo("", file=output)
    
    for r in sorted(res['need_webpages']):
        if generate:
            gen_r = MDInventoryFile(r)
            gen_r.add_key("modalname", r)
            gen_r.add_key("stonetype")
            gen_r.add_key("origin")
            gen_r.add_key("description")
            gen_r.add_key("color")
            gen_r.add_key("draft", "True")
        click.echo(r, file=output)


@cli.command()
@click.argument('xls_file', default="All.xls", required=True)
@click.option('--output', '-o', default=None, type=click.File('w'), help="File to store output.")
def np(xls_file, output):
    """Stones that Need Pictures on stoneapi.org"""

    allxls = XLSInventory(xls_file)
    inv = allxls.df['name'].tolist()
    pictures = _discover_pictures()
    mdfiles = _discover_mdfiles(without_file_extension=True)
    
    res = _compare(inv, pictures, mdfiles)
    click.echo("# {0}".format(str(dt.now())), file=output)
    click.echo("# Need Pictures: {} colors".format(len(res['need_pictures']), file=output))
    click.echo("", file=output)
    for r in sorted(res['need_pictures']):
        click.echo(r, file=output)



class Item(object):

    def __init__(self, image_wrapper):
        self.wrap = image_wrapper
        
        # regex patterns
        name_pat = re.compile("(.+)\((.+)\)")
        id_pat = re.compile("GetvPage\((\d+)\)")
       
 
        # find ID
        try:
            id_elem = self.wrap.find("a", {"onclick":lambda value: value and value.startswith("GetvPage")}).attrs['onclick']
            id_match = id_pat.match(id_elem)
            if id_match is not None:
                self.id = id_match.group(1)
            else:
                self.id = ""
        except AttributeError as aex:
            self.id = ""
            print (aex) 
        
        
        #find name
        try:
            name_elem = self.wrap.find("a", {"class":"fancybox"}).attrs['title']
            name_match = name_pat.match(name_elem).group(1).strip().lower()
            if name_match is not None:
                self.name = name_match
            else:
                self.name = ""
        except AttributeError as aex:
            self.name = ""
            print (aex)
        

        #find Image URL
        try:
            url = self.wrap.find("a", {"class":"fancybox"}).attrs['href']
            if "imgnotbig" in url.lower():
                self.image_url = "http://67.202.78.104/stonelandweb/image/imgnotBig.png"
            else:
                self.image_url = url
        except AttributeError as aex:
            self.image_url = ""
            print (aex)
        
        
        # Find meta info 
        try:
            minfo = self.wrap.find("a", {"class":"fancybox"}).attrs['title']
            meta_match = name_pat.match(minfo).group(2).strip().lower()
            if meta_match is not None:
                self.category = meta_match.split("|")[0].strip()
                self.finish = meta_match.split("|")[1].strip()
                self.thickness = meta_match.split("|")[2].strip()
            else:
                self.category = ""
                self.finish = ""
                self.thickness = ""    
        except AttributeError as aex:
            self.category = ""
            self.finish = ""
            self.thickness = ""    
           
            print (aex)



class RTInventory(object):
    
    def __init__(self):
        self.base_url = "http://67.202.78.104/stonelandweb/defaultAjax.aspx?act=ajax&page=1&perpage=-1&searchType=1"
        self.item_url = "http://67.202.78.104/stonelandweb/defaultAjax.aspx?act=GetvPage&ItemID="
        self.session = requests.session()
        r = self.session.get(self.base_url)
        self.soup = bs(r.content, "lxml")
        self.data = []
        self._collect_data()
        
    def _collect_data(self):
        
        img_wrappers = self.soup.find_all("div", {"class":"ImgWrap"})
        for wrapper in img_wrappers:
            item = Item(wrapper)
            self.data.append(item) 


class ItemDetail(object):
        
    def __init__(self, item_id, session=None):
        
        self.bundles = []
        self.id = item_id
        if session is None:
            self.session = requests.session()
        else:
            self.session = session
        
        self.url = "http://67.202.78.104/stonelandweb/defaultAjax.aspx?act=GetvPage&ItemID=" + str(self.id)
        r = self.session.get(self.url)
        self.soup = bs(r.content, "lxml")
        raw_bundles = self.soup.find_all("div", {"class":"col-xs-12 col-sm-6 col-md-4"})
       
        # regex patterns 
        bundle_match = re.compile("Bundle\s+#:\s+(\d+)")
        size_match = re.compile("Avg\s+Size:\s+(.+?)\s+SF")
        quantity_match = re.compile("Qty:\s*(.+?)\s+SF")

        # find details in each bundle
        for rb in raw_bundles:
            d = {}
            img = rb.find("img").attrs["src"]
            if "imgnotbig" in img.lower():
                d['image'] = "http://67.202.78.104/stonelandweb/image/imgnotbig.png"
            else: 
                d['image'] = img

            raw_info = rb.find("input", {"id":re.compile("ProductName_\d+")}).attrs['value']
            raw_info = html.unescape(raw_info)
            
            raw_qty = quantity_match.search(raw_info)
            if raw_qty is not None:
                total_sqft = raw_qty.group(1).split("/")[1]
                total_slabs = raw_qty.group(1).split("/")[0].strip().split(" ")[0]
                d['total_sqft'] = total_sqft
                d['total_slabs'] = total_slabs
            else:
                d['total_sqft'] = ""
                d['total_slabs'] = ""
            
            bno = bundle_match.search(raw_info)
            if bno is not None:
                d['bundle_id'] = bno.group(1)
            else:
                d['bundle_id'] = ""
            
            raw_dims = size_match.search(raw_info)
            if raw_dims is not None:
                a = raw_dims.group(1).split("=")[0].split("x")[0].replace('"','').strip()
                b = raw_dims.group(1).split("=")[0].split("x")[1].replace('"','').strip()
                slab_sqft = raw_dims.group(1).split("=")[0].split("x")[1].replace('"','').strip()
                d['slab_sqft'] = slab_sqft
                try:
                    fa = float(a)
                    fb = float(b)
                    if fa > fb:
                        d['length'] = a
                        d['height'] = b
                    elif fa < fb:
                        d['length'] = b
                        d['height'] = a
                except ValueError as ve:
                    print (ve)
            else:
                d['length'] = ""
                d['height'] = ""
                d['slab_sqft'] = ""
                
                
             
            #d['raw_info'] = raw_info
            self.bundles.append(d)
        
         
@cli.command()
@click.argument('xls_file', default="All.xls", required=True)
@click.option('--output', '-o', default=None, type=click.File('w'), help="File to store output.")
def ni(xls_file, output):
    """Stones that Need Investigation"""

    allxls = XLSInventory(xls_file)
    inv = allxls.df['name'].tolist()
    pictures = _discover_pictures()
    mdfiles = _discover_mdfiles(without_file_extension=True)
    
    res = _compare(inv, pictures, mdfiles)
    click.echo("# {0}".format(str(dt.now())), file=output)
    click.echo("# Need Investigation: {} colors".format(len(res['need_investigation']), file=output))
    click.echo("", file=output)
    for r in sorted(res['need_investigation']):
        click.echo(r, file=output)

@cli.command()
def update_descriptions():
    """Update descriptions of all md files. Template in magi.py."""
    mdfiles = _discover_mdfiles()
    for name in mdfiles:
        click.echo("rewriting {0}'s description".format(name))
        _add_description(name)

if __name__ == "__main__":
    cli()
