import pyarrow.csv as pc, pyarrow as pa, pyarrow.compute as C, pyarrow.parquet as pq
cols=['clock','actionType','subType','description','gameId','period','actionNumber','orderNumber','teamId','scoreHome','scoreAway','personId','subsInPersonId','shotResult','gameDateTimeEst','foulPersonalTotal','qualifiers','assistPersonId','possession','shotValue']
src='/home/pedrofvgomes/Desktop/mestrado/challenge-two/data/csv/kaggle_eoinamoore_historical_nba/PlayByPlay.csv'
types={c:pa.string() for c in cols}
for c in ['assistPersonId','possession','gameId','period','actionNumber','orderNumber','teamId','personId','subsInPersonId']: types[c]=pa.float64()
r=pc.open_csv(src,read_options=pc.ReadOptions(block_size=1<<26),convert_options=pc.ConvertOptions(include_columns=cols,column_types=types))
w=None;n=0
for b in r:
    g=b.column('gameId')
    m=C.and_(C.greater_equal(g,22000000),C.less(g,22600000))
    t=pa.Table.from_batches([b]).filter(m)
    if t.num_rows==0: continue
    if w is None: w=pq.ParquetWriter('pbp.parquet',t.schema)
    w.write_table(t); n+=t.num_rows
w.close(); print(n)
