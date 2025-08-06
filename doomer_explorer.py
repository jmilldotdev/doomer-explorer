import streamlit as st
import json
import pandas as pd
import datetime
from collections import defaultdict
import plotly.express as px
import plotly.graph_objects as go

# Configure page
st.set_page_config(page_title="Doomer Message Explorer", page_icon="🔍", layout="wide")


@st.cache_data
def load_data():
    """Load and process the doomer data with caching"""
    with st.spinner("Loading massive JSON file..."):
        with open("doomer.json", "r", encoding="utf-8") as f:
            data = json.load(f)

    with st.spinner("Processing messages from ALL channels..."):
        all_messages = []

        # Process all channels, not just 'dnd'
        for channel_name, channel_data in data.items():
            st.write(
                f"***debug*** Processing {channel_name}: {len(channel_data['messages'])} messages"
            )

            for msg in channel_data["messages"]:
                # Calculate reactions (0 if no reactions)
                total_reactions = 0
                reaction_count = 0
                reactions = []

                if msg["reactions"]:
                    total_reactions = sum(
                        reaction["count"] for reaction in msg["reactions"]
                    )
                    reaction_count = len(msg["reactions"])
                    reactions = msg["reactions"]

                # Convert timestamp
                timestamp = datetime.datetime.fromisoformat(
                    msg["timestamp"].replace("Z", "+00:00")
                )

                message_data = {
                    "id": msg["id"],
                    "timestamp": timestamp,
                    "timestamp_str": timestamp.strftime("%Y-%m-%d %H:%M:%S"),
                    "date": timestamp.date(),
                    "author": msg["author"]["name"],
                    "content": msg["content"],
                    "content_preview": msg["content"][:100]
                    + ("..." if len(msg["content"]) > 100 else ""),
                    "total_reactions": total_reactions,
                    "reaction_count": reaction_count,
                    "reactions": reactions,
                    "channel": channel_name,
                }
                all_messages.append(message_data)

    return data, all_messages


# Load data
try:
    data, all_messages = load_data()
    messages_with_reactions = [
        msg for msg in all_messages if msg["total_reactions"] > 0
    ]
    total_messages = sum(
        len(channel_data["messages"]) for channel_data in data.values()
    )
    st.success(
        f"Loaded {total_messages} total messages from {len(data)} channels, {len(messages_with_reactions)} with reactions"
    )
except Exception as e:
    st.error(f"Error loading data: {e}")
    st.stop()

# Main app
st.title("🔍 Doomer Discord Message Explorer")
st.markdown("---")

# Sidebar filters
st.sidebar.header("🎛️ Filters")

# Basic stats in sidebar
with st.sidebar:
    st.subheader("📊 Quick Stats")
    if messages_with_reactions:
        max_reactions = max(msg["total_reactions"] for msg in messages_with_reactions)
        avg_reactions = sum(
            msg["total_reactions"] for msg in messages_with_reactions
        ) / len(messages_with_reactions)

        st.metric("Messages with reactions", len(messages_with_reactions))
        st.metric("Max reactions on one message", max_reactions)
        st.metric("Average reactions per message", f"{avg_reactions:.1f}")

        # Reaction distribution
        reaction_counts = [msg["total_reactions"] for msg in messages_with_reactions]
        counts_3plus = len([r for r in reaction_counts if r >= 3])
        counts_5plus = len([r for r in reaction_counts if r >= 5])
        counts_10plus = len([r for r in reaction_counts if r >= 10])

        st.write("**Reaction Distribution:**")
        st.write(f"3+ reactions: {counts_3plus}")
        st.write(f"5+ reactions: {counts_5plus}")
        st.write(f"10+ reactions: {counts_10plus}")

# Filters
channels = sorted(list(set([msg["channel"] for msg in all_messages])))
selected_channel = st.sidebar.selectbox("Channel", ["All"] + channels)

authors = sorted(list(set([msg["author"] for msg in all_messages])))
selected_author = st.sidebar.selectbox("Author", ["All"] + authors)

# Text search filter
st.sidebar.markdown("**🔍 Full Text Search:**")
search_query = st.sidebar.text_input(
    "Search message content",
    placeholder="Enter keywords to search...",
    help="Search is case-insensitive and matches partial words",
)

# Search options
if search_query:
    case_sensitive = st.sidebar.checkbox("Case sensitive search")
    exact_match = st.sidebar.checkbox(
        "Exact phrase match", help="Match the exact phrase instead of individual words"
    )

min_reactions = st.sidebar.slider(
    "Minimum reactions",
    min_value=0,
    max_value=max([msg["total_reactions"] for msg in all_messages])
    if all_messages
    else 10,
)

# Message length filter
if all_messages:
    max_msg_length = max(len(msg["content"]) for msg in all_messages)
    min_msg_length = min(len(msg["content"]) for msg in all_messages)

    st.sidebar.markdown("**📏 Message Length Filter:**")
    length_range = st.sidebar.slider(
        "Character count range",
        min_value=min_msg_length,
        max_value=max_msg_length,
        value=(min_msg_length, max_msg_length),
        help=f"Filter by message length (min: {min_msg_length}, max: {max_msg_length})",
    )

    # LMAO filter
    st.sidebar.markdown("**😂 LMAO Reactions Filter:**")
    show_lmao_only = st.sidebar.checkbox("Show only messages with :lmao: reactions")

    if show_lmao_only:
        # Get all messages with lmao reactions and find the max count
        lmao_messages = []
        for msg in messages_with_reactions:
            lmao_count = 0
            for reaction in msg["reactions"]:
                if reaction["emoji"]["name"].lower() == "lmao":
                    lmao_count += reaction["count"]
            if lmao_count > 0:
                lmao_messages.append((msg, lmao_count))

        if lmao_messages:
            max_lmao = max(count for _, count in lmao_messages)
            min_lmao_filter = st.sidebar.slider(
                "Minimum :lmao: reactions",
                min_value=1,
                max_value=max_lmao,
                value=1,
                help=f"Filter by number of :lmao: reactions (max in data: {max_lmao})",
            )
        else:
            st.sidebar.write("No :lmao: reactions found in data")
            min_lmao_filter = 0

sort_options = {
    "Most Reactions": "total_reactions",
    "Most :lmao: Reactions": "lmao_reactions",
    "Most Recent": "timestamp",
    "Most Emoji Types": "reaction_count",
    "Longest Messages": "message_length",
    "Shortest Messages": "message_length_asc",
    "Oldest": "timestamp_asc",
}
sort_by = st.sidebar.selectbox("Sort by", list(sort_options.keys()))

# Date range filter
if all_messages:
    dates = [msg["date"] for msg in all_messages]
    min_date, max_date = min(dates), max(dates)

    date_range = st.sidebar.date_input("Date range", value=[min_date, max_date])

# Filter messages - start with all messages since we can now filter to 0 reactions
filtered_messages = all_messages.copy()

# Apply filters
if selected_channel != "All":
    filtered_messages = [
        msg for msg in filtered_messages if msg["channel"] == selected_channel
    ]

if selected_author != "All":
    filtered_messages = [
        msg for msg in filtered_messages if msg["author"] == selected_author
    ]

filtered_messages = [
    msg for msg in filtered_messages if msg["total_reactions"] >= min_reactions
]

# Apply message length filter
if all_messages and "length_range" in locals():
    min_length, max_length = length_range
    filtered_messages = [
        msg
        for msg in filtered_messages
        if min_length <= len(msg["content"]) <= max_length
    ]

# Apply text search filter
if search_query:

    def matches_search(msg_content, query, case_sensitive, exact_match):
        if not case_sensitive:
            msg_content = msg_content.lower()
            query = query.lower()

        if exact_match:
            return query in msg_content
        else:
            # Split query into words and check if all words are present
            query_words = query.split()
            return all(word in msg_content for word in query_words)

    filtered_messages = [
        msg
        for msg in filtered_messages
        if matches_search(msg["content"], search_query, case_sensitive, exact_match)
    ]

# Apply LMAO filter
if all_messages and "show_lmao_only" in locals() and show_lmao_only:

    def get_lmao_count(msg):
        count = 0
        for reaction in msg["reactions"]:
            if reaction["emoji"]["name"].lower() == "lmao":
                count += reaction["count"]
        return count

    filtered_messages = [
        msg for msg in filtered_messages if get_lmao_count(msg) >= min_lmao_filter
    ]

# Date filter
if len(date_range) == 2:
    start_date, end_date = date_range
    filtered_messages = [
        msg for msg in filtered_messages if start_date <= msg["date"] <= end_date
    ]

# Sort messages
sort_key = sort_options[sort_by]
if sort_key == "timestamp_asc":
    filtered_messages.sort(key=lambda x: x["timestamp"], reverse=False)
elif sort_key == "message_length":
    filtered_messages.sort(key=lambda x: len(x["content"]), reverse=True)
elif sort_key == "message_length_asc":
    filtered_messages.sort(key=lambda x: len(x["content"]), reverse=False)
elif sort_key == "lmao_reactions":

    def get_lmao_count(msg):
        count = 0
        for reaction in msg["reactions"]:
            if reaction["emoji"]["name"].lower() == "lmao":
                count += reaction["count"]
        return count

    filtered_messages.sort(key=get_lmao_count, reverse=True)
else:
    reverse = sort_key != "timestamp"
    filtered_messages.sort(key=lambda x: x[sort_key], reverse=reverse)

# Main content
col1, col2 = st.columns([2, 1])

with col1:
    st.subheader(f"📝 Messages ({len(filtered_messages)} found)")

    # Pagination
    messages_per_page = st.selectbox("Messages per page", [10, 20, 50, 100], index=1)

    if filtered_messages:
        # Page selector
        total_pages = (len(filtered_messages) - 1) // messages_per_page + 1
        page = st.number_input("Page", min_value=1, max_value=total_pages) - 1

        start_idx = page * messages_per_page
        end_idx = min(start_idx + messages_per_page, len(filtered_messages))

        st.write(
            f"Showing {start_idx + 1}-{end_idx} of {len(filtered_messages)} messages"
        )

        # Display messages
        for i, msg in enumerate(filtered_messages[start_idx:end_idx]):
            # Create a cleaner title for the expander
            msg_length = len(msg["content"])

            # Calculate lmao count for display
            lmao_count = 0
            for reaction in msg["reactions"]:
                if reaction["emoji"]["name"].lower() == "lmao":
                    lmao_count += reaction["count"]

            # Build title with search indicator
            title_parts = [f"🔥 {msg['total_reactions']} reactions"]

            if search_query:
                title_parts.append("🔍 match")

            if lmao_count > 0:
                title_parts.append(f"😂 {lmao_count} lmao")

            title_parts.extend(
                [
                    f"📏 {msg_length} chars",
                    f"#{msg['channel']}",
                    msg["author"],
                    msg["timestamp_str"],
                ]
            )

            title = " • ".join(title_parts)

            with st.expander(title, expanded=False):
                # Message info in a nice layout
                col1, col2, col3 = st.columns([2, 1, 1])

                with col1:
                    st.markdown(f"**📍 Channel:** `#{msg['channel']}`")
                    st.markdown(f"**👤 Author:** `{msg['author']}`")

                with col2:
                    st.markdown(f"**📅 Date:** {msg['timestamp_str']}")
                    st.markdown(
                        f"**🆔 ID:** `{msg['id'][-8:]}`"
                    )  # Show last 8 chars of ID

                with col3:
                    st.markdown(f"**⚡ Total Reactions:** {msg['total_reactions']}")
                    st.markdown(f"**🎭 Emoji Types:** {msg['reaction_count']}")
                    st.markdown(f"**📏 Length:** {len(msg['content'])} chars")

                    # Content section with better formatting
                st.markdown("---")
                st.markdown("**💬 Message Content:**")

                # Highlight search terms if there's a search query
                content_to_display = msg["content"]
                if search_query:
                    # Simple highlighting by wrapping matches in **bold**
                    if not case_sensitive:
                        search_terms = (
                            search_query.lower().split()
                            if not exact_match
                            else [search_query.lower()]
                        )
                        content_lower = content_to_display.lower()
                    else:
                        search_terms = (
                            search_query.split() if not exact_match else [search_query]
                        )
                        content_lower = content_to_display

                    # For exact match, just highlight the exact phrase
                    if exact_match:
                        if not case_sensitive:
                            import re

                            pattern = re.compile(re.escape(search_query), re.IGNORECASE)
                            content_to_display = pattern.sub(
                                f"**{search_query}**", content_to_display
                            )
                        else:
                            content_to_display = content_to_display.replace(
                                search_query, f"**{search_query}**"
                            )
                    else:
                        # For word search, highlight each word
                        for term in search_terms:
                            if term in content_lower:
                                # Find actual case in original text for highlighting
                                import re

                                if not case_sensitive:
                                    pattern = re.compile(re.escape(term), re.IGNORECASE)
                                    content_to_display = pattern.sub(
                                        f"**{term}**", content_to_display
                                    )
                                else:
                                    content_to_display = content_to_display.replace(
                                        term, f"**{term}**"
                                    )

                # Use a quote-style display for the message content
                st.markdown(f"> {content_to_display}")

                # Reactions section with better styling
                st.markdown("---")
                st.markdown(f"**🎉 Reactions ({msg['total_reactions']} total):**")

                # Create a more visual reaction display
                reaction_text = ""
                for reaction in msg["reactions"]:
                    emoji_name = reaction["emoji"]["name"]
                    count = reaction["count"]
                    reaction_text += f"**:{emoji_name}:** `{count}` • "

                # Remove the trailing bullet
                reaction_text = reaction_text.rstrip(" • ")
                st.markdown(reaction_text)
    else:
        st.info("No messages match the current filters.")

with col2:
    st.subheader("📊 Analytics")

    if filtered_messages:
        # Top reactions chart
        all_emoji_counts = defaultdict(int)
        for msg in filtered_messages:
            for reaction in msg["reactions"]:
                all_emoji_counts[reaction["emoji"]["name"]] += reaction["count"]

        if all_emoji_counts:
            top_emojis = sorted(
                all_emoji_counts.items(), key=lambda x: x[1], reverse=True
            )[:10]

            fig_emoji = px.bar(
                x=[count for _, count in top_emojis],
                y=[emoji for emoji, _ in top_emojis],
                orientation="h",
                title="Top 10 Emojis",
                labels={"x": "Total Count", "y": "Emoji"},
            )
            fig_emoji.update_layout(height=400)
            st.plotly_chart(fig_emoji, use_container_width=True)

        # Author breakdown
        author_stats = defaultdict(lambda: {"count": 0, "total_reactions": 0})
        for msg in filtered_messages:
            author_stats[msg["author"]]["count"] += 1
            author_stats[msg["author"]]["total_reactions"] += msg["total_reactions"]

        st.write("**Author Stats:**")
        for author, stats in sorted(
            author_stats.items(), key=lambda x: x[1]["total_reactions"], reverse=True
        ):
            st.write(
                f"**{author}:** {stats['count']} msgs, {stats['total_reactions']} reactions"
            )

        # Timeline
        if len(filtered_messages) > 1:
            df_timeline = pd.DataFrame(
                [
                    {"date": msg["date"], "reactions": msg["total_reactions"]}
                    for msg in filtered_messages
                ]
            )

            daily_reactions = (
                df_timeline.groupby("date")["reactions"].sum().reset_index()
            )

            fig_timeline = px.line(
                daily_reactions, x="date", y="reactions", title="Reactions Over Time"
            )
            fig_timeline.update_layout(height=300)
            st.plotly_chart(fig_timeline, use_container_width=True)

# Footer
st.markdown("---")
st.markdown("🤖 Built with Streamlit • Data from Discord export")
